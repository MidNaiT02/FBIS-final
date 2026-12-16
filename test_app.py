"""Integration checks for the exam prototype. Run: python test_app.py"""
import os
import shutil
import sqlite3
import tempfile

ROOT = os.path.dirname(__file__)
tmpdir = tempfile.mkdtemp(prefix="fbis-test-")
tmp = os.path.join(tmpdir, "qazaq_republic_test.db")
shutil.copy(os.path.join(ROOT, "data", "qazaq_republic.db"), tmp)
os.environ["QR_DB"] = tmp
os.environ["QR_BACKUP_DIR"] = os.path.join(tmpdir,"backups")

from fastapi.testclient import TestClient
import app as A

with TestClient(A.app) as c:
    def token(username, password):
        response = c.post("/api/login", json={"username": username, "password": password})
        assert response.status_code == 200, response.text
        return {"Authorization": "Bearer " + response.json()["token"]}

    manager = token("manager", "manager123")
    operator = token("operator", "operator123")
    customer_demo = token("customer", "customer123")
    assert c.post("/api/login", json={"username": "operator", "password": "wrong"}).status_code == 401
    assert c.get("/api/orders").status_code == 401

    # Exam data-volume and supplier requirements.
    con = sqlite3.connect(tmp)
    counts = {table: con.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
              for table in ("Customers", "Products", "Suppliers", "Orders", "Inventory")}
    con.close()
    assert counts["Products"] >= 20 and counts["Suppliers"] >= 20, counts
    assert counts["Customers"] >= 20 and counts["Orders"] >= 20 and counts["Inventory"] >= 20
    print("main-table record counts:", counts)
    # Database-level guards reject invalid values even if an API validation is bypassed.
    bad = sqlite3.connect(tmp)
    try:
        bad.execute("UPDATE Inventory SET stock_qty=-1 WHERE rowid=(SELECT rowid FROM Inventory LIMIT 1)")
        raise AssertionError("negative inventory was accepted")
    except sqlite3.IntegrityError:
        bad.rollback()
    try:
        bad.execute("UPDATE Products SET price=-1 WHERE product_id=1")
        raise AssertionError("negative product price was accepted")
    except sqlite3.IntegrityError:
        bad.rollback()
    try:
        bad.execute("UPDATE OrderItems SET quantity=0 WHERE order_item_id=1")
        raise AssertionError("zero order-item quantity was accepted")
    except sqlite3.IntegrityError:
        bad.rollback()
    bad.close()

    # Migration reconciles synthetic chronology, payments and opening stock ledger.
    con = sqlite3.connect(tmp)
    assert con.execute("""SELECT COUNT(*) FROM Orders o JOIN Customers cu ON cu.customer_id=o.customer_id
                          WHERE datetime(o.created_at)<datetime(cu.created_at)""").fetchone()[0] == 0
    assert con.execute("SELECT COUNT(*) FROM Orders WHERE status='cancelled' AND payment_status='paid'").fetchone()[0] == 0
    con.close()

    # Existing staff order flow and store-level access control.
    catalog = c.get("/api/catalog", headers=operator).json()
    variant_id = catalog["variants"][0]["variant_id"]
    stock_rows = c.get(f"/api/stock?variant_id={variant_id}", headers=operator).json()
    # Current team routing prefers a store in the delivery city, then stock and store ID.
    best = max((r for r in stock_rows if r["stock_qty"] >= 1),
               key=lambda r: (r["city"].casefold() == "almaty", r["stock_qty"], -r["store_id"]))
    r = c.post("/api/orders", headers=operator, json={"customer_name": "Test User", "phone": "+77001112233",
                                                       "city": "Almaty", "variant_id": variant_id, "quantity": 1})
    assert r.status_code == 200, r.text
    staff_order = r.json()
    assert staff_order["store_id"] == best["store_id"]
    assert staff_order["stock_left"] == best["stock_qty"] - 1
    assert staff_order["payment_status"] == "paid"
    assert c.patch(f"/api/orders/{staff_order['order_id']}/status", headers=operator,
                   json={"status": "packed"}).status_code == 403
    # A multi-line order is represented once, with its lines nested underneath.
    product_variants = [v["variant_id"] for v in catalog["variants"] if v["product_id"] == catalog["variants"][0]["product_id"]][:2]
    if len(product_variants) == 2:
        multi_order = c.post("/api/orders", headers=operator, json={
            "customer_name": "Multi Item Buyer", "phone": "+77001112239", "city": "Almaty",
            "items": [{"variant_id": v, "quantity": 1} for v in product_variants]})
        assert multi_order.status_code == 200, multi_order.text
        order_rows = c.get("/api/orders", headers=manager).json()
        grouped_order = next(o for o in order_rows if o["order_id"] == multi_order.json()["order_id"])
        assert len(grouped_order["items"]) == 2
    erp_after_staff_order = c.get("/api/erp/summary", headers=manager).json()
    assert erp_after_staff_order["paid_sales_total"] >= staff_order["total"]
    stock_ledger = c.get(f"/api/inventory/movements?variant_id={variant_id}&limit=20", headers=operator).json()
    assert any(m["movement_type"] == "sale_reservation" and m["reference_id"] == staff_order["order_id"] for m in stock_ledger)
    wrong_store_id = (staff_order["store_id"] % 12) + 1
    wrong_store = token(f"store{wrong_store_id:02d}", f"store{wrong_store_id:02d}")
    assert c.patch(f"/api/orders/{staff_order['order_id']}/status", headers=wrong_store,
                   json={"status": "packed"}).status_code == 403
    right_store = token(f"store{staff_order['store_id']:02d}", f"store{staff_order['store_id']:02d}")
    assert c.patch(f"/api/orders/{staff_order['order_id']}/status", headers=right_store,
                   json={"status": "shipped"}).status_code == 409
    for status in ("packed", "shipped", "delivered"):
        response = c.patch(f"/api/orders/{staff_order['order_id']}/status", headers=right_store, json={"status": status})
        assert response.status_code == 200, response.text

    # Customer registration, cart, test payment and customer-only order tracking.
    reg = c.post("/api/register", json={"name": "Demo Buyer", "phone": "+77009990001", "city": "Almaty",
                                         "username": "demobuyer", "password": "demopassword1"})
    assert reg.status_code == 200, reg.text
    buyer = token("demobuyer", "demopassword1")
    buyer_order = c.post("/api/orders", headers=buyer, json={"address": "Abay 1", "items": [{"variant_id": variant_id, "quantity": 1}]})
    assert buyer_order.status_code == 200, buyer_order.text
    bo = buyer_order.json()
    buyer_store = token(f"store{bo['store_id']:02d}", f"store{bo['store_id']:02d}")
    assert bo["payment_status"] == "pending"
    pending_erp = c.get("/api/erp/summary", headers=manager).json()
    assert pending_erp["pending_checkout_value"] >= bo["total"]
    assert c.get("/api/orders", headers=buyer).status_code == 403
    assert c.get("/api/my/orders", headers=buyer).json()[0]["order_id"] == bo["order_id"]
    assert c.patch(f"/api/orders/{bo['order_id']}/status", headers=buyer_store, json={"status": "packed"}).status_code == 409
    paid = c.post(f"/api/orders/{bo['order_id']}/pay", headers=buyer, json={"address": "Abay 1", "method": "card"})
    assert paid.status_code == 200 and paid.json()["payment_status"] == "paid"
    assert "no real money" in paid.json()["mode"]
    paid_erp = c.get("/api/erp/summary", headers=manager).json()
    assert paid_erp["pending_checkout_value"] < pending_erp["pending_checkout_value"]
    assert paid_erp["paid_sales_total"] >= pending_erp["paid_sales_total"] + bo["total"]
    assert c.patch(f"/api/orders/{bo['order_id']}/status", headers=buyer_store, json={"status": "packed"}).status_code == 200

    # CRM auto-promotion after the third delivered order.
    # Complete the customer's paid order, then create and complete two more purchases.
    for status in ("shipped", "delivered"):
        assert c.patch(f"/api/orders/{bo['order_id']}/status", headers=buyer_store, json={"status": status}).status_code == 200
    for n in range(2):
        new = c.post("/api/orders", headers=buyer, json={"address": "Abay 1", "variant_id": variant_id, "quantity": 1})
        assert new.status_code == 200, new.text
        no = new.json()
        assert c.post(f"/api/orders/{no['order_id']}/pay", headers=buyer, json={"address": "Abay 1", "method": "wallet"}).status_code == 200
        buyer_store_for_order = token(f"store{no['store_id']:02d}", f"store{no['store_id']:02d}")
        for status in ("packed", "shipped", "delivered"):
            assert c.patch(f"/api/orders/{no['order_id']}/status", headers=buyer_store_for_order, json={"status": status}).status_code == 200
    promo_order = c.post("/api/orders", headers=buyer, json={"address": "Abay 1", "variant_id": variant_id, "quantity": 1})
    assert promo_order.status_code == 200, promo_order.text
    assert promo_order.json()["promo_code"] == "LOYAL10" and promo_order.json()["discount_amount"] > 0
    crm = c.get("/api/crm/segments", headers=manager)
    assert crm.status_code == 200 and crm.json()["promotion"]["code"] == "LOYAL10"
    # Customer registration and staff orders added profiles after the initial count.
    with sqlite3.connect(tmp) as snapshot:
        latest_count = snapshot.execute("SELECT COUNT(*) FROM Customers").fetchone()[0]
    assert sum(crm.json()["summary"].values()) == latest_count
    assert len(crm.json()["customers"]) == min(100, latest_count)
    assert crm.json()["customer_list_limit"] == 100

    # Supply chain: suggestions, purchase order and goods receipt update stock.
    suggestions = c.get("/api/reorder-suggestions", headers=manager)
    assert suggestions.status_code == 200 and suggestions.json()
    con = sqlite3.connect(tmp)
    supplier_id, po_variant = con.execute("""SELECT sp.supplier_id,v.variant_id FROM SupplierProducts sp
        JOIN ProductVariants v ON v.product_id=sp.product_id ORDER BY sp.supplier_id,v.variant_id LIMIT 1""").fetchone()
    con.close()
    purchase = c.post("/api/purchase-orders", headers=manager,
                      json={"supplier_id": supplier_id, "variant_id": po_variant, "store_id": 1, "quantity": 7})
    assert purchase.status_code == 200, purchase.text
    poid = purchase.json()["purchase_order_id"]
    before = c.get(f"/api/stock?variant_id={po_variant}", headers=operator).json()
    before_qty = next(x["stock_qty"] for x in before if x["store_id"] == 1)
    received = c.patch(f"/api/purchase-orders/{poid}/receive", headers=manager, json={})
    assert received.status_code == 200, received.text
    after = c.get(f"/api/stock?variant_id={po_variant}", headers=operator).json()
    after_qty = next(x["stock_qty"] for x in after if x["store_id"] == 1)
    assert after_qty == before_qty + 7
    assert c.patch(f"/api/purchase-orders/{poid}/receive", headers=manager, json={}).status_code == 409
    po_movements = c.get(f"/api/inventory/movements?variant_id={po_variant}&limit=50", headers=manager).json()
    assert any(m["movement_type"] == "purchase_receipt" and m["reference_id"] == poid for m in po_movements)
    # Store staff stock corrections are transactional and recorded as signed movements.
    store_one = token("store01", "store01")
    adjusted = c.put("/api/stock", headers=store_one, json={"variant_id": po_variant, "stock_qty": after_qty + 2})
    assert adjusted.status_code == 200 and adjusted.json()["quantity_delta"] == 2
    po_movements = c.get(f"/api/inventory/movements?variant_id={po_variant}&limit=50", headers=manager).json()
    assert any(m["movement_type"] == "manual_adjustment" and m["created_by"] == "store01" for m in po_movements)
    assert c.get("/api/suppliers", headers=manager).json()
    assert c.get("/api/purchase-orders", headers=manager).json()

    # Process & Supply Chain additions: order history, multi-line purchase order, low-stock -> PO -> receipt.
    hist = c.get(f"/api/orders/{bo['order_id']}/history", headers=buyer)
    assert hist.status_code == 200, hist.text
    events = [(h["event"], h["to_status"]) for h in hist.json()["history"]]
    assert events == [("created", "new"), ("payment", "new"), ("status", "packed"), ("status", "shipped"), ("status", "delivered")], events
    assert all("user" not in h for h in hist.json()["history"])             # customer view hides staff usernames
    assert c.get(f"/api/orders/{bo['order_id']}/history", headers=customer_demo).status_code == 404   # not their order
    assert c.get(f"/api/orders/{bo['order_id']}/history", headers=buyer_store).status_code == 200
    other = token(f"store{(bo['store_id'] % 12) + 1:02d}", f"store{(bo['store_id'] % 12) + 1:02d}")
    assert c.get(f"/api/orders/{bo['order_id']}/history", headers=other).status_code == 403
    # Invalid transition and unauthorised role are rejected.
    assert c.patch(f"/api/orders/{bo['order_id']}/status", headers=buyer_store, json={"status": "packed"}).status_code == 409
    assert c.patch(f"/api/orders/{bo['order_id']}/status", headers=buyer, json={"address": "Abay 1", "status": "packed"}).status_code == 403
    # Cancellation restores stock, writes history, and a cancelled order cannot be advanced.
    cv = c.get("/api/catalog", headers=operator).json()["variants"][1]["variant_id"]
    cancel_order = c.post("/api/orders", headers=buyer, json={"address": "Abay 1", "items": [{"variant_id": cv, "quantity": 2}]}).json()
    cstore = token(f"store{cancel_order['store_id']:02d}", f"store{cancel_order['store_id']:02d}")
    qty_reserved = next(x["stock_qty"] for x in c.get(f"/api/stock?variant_id={cv}", headers=operator).json() if x["store_id"] == cancel_order["store_id"])
    assert c.post(f"/api/orders/{cancel_order['order_id']}/pay", headers=buyer, json={"address": "Abay 1", "method": "card"}).status_code == 200
    assert c.patch(f"/api/orders/{cancel_order['order_id']}/status", headers=cstore, json={"status": "cancelled"}).status_code == 200
    cancelled_customer_orders = c.get("/api/my/orders", headers=buyer).json()
    cancelled_row = next(row for row in cancelled_customer_orders if row["order_id"] == cancel_order["order_id"])
    assert cancelled_row["payment_status"] == "refunded"
    with sqlite3.connect(tmp) as con:
        assert con.execute("SELECT status FROM Payments WHERE order_id=?", (cancel_order["order_id"],)).fetchone()[0] == "refunded"
    qty_restored = next(x["stock_qty"] for x in c.get(f"/api/stock?variant_id={cv}", headers=operator).json() if x["store_id"] == cancel_order["store_id"])
    assert qty_restored == qty_reserved + 2
    assert c.patch(f"/api/orders/{cancel_order['order_id']}/status", headers=cstore, json={"status": "packed"}).status_code == 409
    chist = c.get(f"/api/orders/{cancel_order['order_id']}/history", headers=cstore).json()["history"]
    assert chist[-1]["event"] == "cancelled" and chist[-1]["to_status"] == "cancelled"
    # Multi-line purchase order for one supplier; receiving raises every line.
    con = sqlite3.connect(tmp)
    sup2, pid2 = con.execute("SELECT supplier_id,product_id FROM SupplierProducts ORDER BY supplier_id LIMIT 1").fetchone()
    vids = [r[0] for r in con.execute("SELECT variant_id FROM ProductVariants WHERE product_id=? ORDER BY variant_id LIMIT 2", (pid2,))]
    con.close()
    multi = c.post("/api/purchase-orders", headers=manager,
                   json={"supplier_id": sup2, "store_id": 2, "items": [{"variant_id": v, "quantity": 4} for v in vids]})
    assert multi.status_code == 200 and multi.json()["lines"] == len(vids), multi.text
    po_rows = c.get("/api/purchase-orders", headers=manager).json()
    grouped_po = next(po for po in po_rows if po["purchase_order_id"] == multi.json()["purchase_order_id"])
    assert len(grouped_po["items"]) == len(vids)
    assert grouped_po["total_quantity"] == 4 * len(vids)
    assert c.post("/api/purchase-orders", headers=manager, json={"supplier_id": sup2}).status_code == 422
    assert c.post("/api/purchase-orders", headers=customer_demo, json={"supplier_id": sup2, "variant_id": vids[0], "quantity": 1}).status_code == 403
    def qty_at(v, st):
        return next(x["stock_qty"] for x in c.get(f"/api/stock?variant_id={v}", headers=operator).json() if x["store_id"] == st)
    b4 = [qty_at(v, 2) for v in vids]
    assert c.patch(f"/api/purchase-orders/{multi.json()['purchase_order_id']}/receive", headers=manager).status_code == 200
    assert [qty_at(v, 2) for v in vids] == [q + 4 for q in b4]
    # Exam story: low-stock row -> suggested qty -> PO -> receive -> stock rises and alert clears.
    alerts = c.get("/api/low-stock", headers=manager).json()
    row = next(a for a in alerts if a["supplier_id"])
    assert row["suggested_reorder_qty"] >= row["reorder_level"] and row["delivery_days"] > 0 and row["suggested_supplier"]
    demo_po = c.post("/api/purchase-orders", headers=manager, json={"supplier_id": row["supplier_id"], "store_id": row["store_id"],
                     "variant_id": row["variant_id"], "quantity": row["suggested_reorder_qty"]}).json()
    assert c.patch(f"/api/purchase-orders/{demo_po['purchase_order_id']}/receive", headers=manager).status_code == 200
    assert qty_at(row["variant_id"], row["store_id"]) == row["stock_qty"] + row["suggested_reorder_qty"]
    assert qty_at(row["variant_id"], row["store_id"]) > row["reorder_level"]

    # AI endpoint: real four-week model output and model validation metadata.
    forecast = c.get("/api/ai/forecast", headers=manager)
    assert forecast.status_code == 200, forecast.text
    assert "Ridge regression" in forecast.json()["model"]
    assert forecast.json()["history_source"] == "SQLite Orders + OrderItems"
    assert forecast.json()["metrics"]["horizon_weeks"] == 4
    assert len(forecast.json()["forecast"]) >= 4
    assert {row["category"] for row in forecast.json()["forecast"]} >= {"Outerwear"}

    # Dashboard KPI definitions, returns and cancellation stock restoration.
    assert c.get("/api/kpis", headers=operator).status_code == 403
    k = c.get("/api/kpis", headers=manager).json()
    assert k["period"].endswith("2026-12-17") or k["period"].split(" to ")[1] > "2026-12-01"
    assert isinstance(k["online_share"], (int, float))
    assert isinstance(k["avg_hours"], (int, float))
    assert isinstance(k["repeat_rate"], (int, float))
    assert isinstance(k["return_rate"], (int, float)) and "order-item lines" in k["return_rate_definition"]
    assert isinstance(k["stockout_rate"], (int, float)) and 0 <= k["stockout_rate"] <= 100
    order_to_cancel = c.post("/api/orders", headers=operator,
        json={"customer_name": "Cancel Buyer", "phone": "+77001112235", "variant_id": variant_id, "quantity": 2}).json()
    pre_cancel = order_to_cancel["stock_left"]
    assert c.patch(f"/api/orders/{order_to_cancel['order_id']}/status", headers=manager,
                   json={"status": "cancelled"}).status_code == 200
    after_cancel = c.get(f"/api/stock?variant_id={variant_id}", headers=operator).json()
    store_qty = next(x["stock_qty"] for x in after_cancel if x["store_id"] == order_to_cancel["store_id"])
    assert store_qty == pre_cancel + 2
    cancel_movements = c.get(f"/api/inventory/movements?variant_id={variant_id}&limit=50", headers=manager).json()
    assert any(m["movement_type"] == "order_cancellation" and m["reference_id"] == order_to_cancel["order_id"] for m in cancel_movements)
    assert c.get("/api/audit", headers=manager).json()
    # Ledger rows cannot be edited or deleted after being written.
    con = sqlite3.connect(tmp)
    try:
        con.execute("UPDATE InventoryMovements SET created_by='tampered' WHERE movement_id=1")
        raise AssertionError("inventory movement ledger allowed an update")
    except sqlite3.IntegrityError:
        con.rollback()
    try:
        con.execute("DELETE FROM InventoryMovements WHERE movement_id=1")
        raise AssertionError("inventory movement ledger allowed a delete")
    except sqlite3.IntegrityError:
        con.rollback()
    ledger_mismatches = con.execute("""SELECT COUNT(*) FROM Inventory i
        LEFT JOIN (SELECT store_id,variant_id,SUM(quantity_delta) q FROM InventoryMovements GROUP BY store_id,variant_id) m
        ON m.store_id=i.store_id AND m.variant_id=i.variant_id WHERE COALESCE(m.q,0)!=i.stock_qty""").fetchone()[0]
    assert ledger_mismatches == 0, ledger_mismatches
    con.close()
    # BI dashboard (Abdulaziz): four KPIs from SQLite that react to new transactions.
    assert c.get("/api/bi/dashboard", headers=operator).status_code == 403
    assert c.get("/api/bi/dashboard?period=7y", headers=manager).status_code == 422
    def bi(period="all"):
        r = c.get(f"/api/bi/dashboard?period={period}", headers=manager)
        assert r.status_code == 200, r.text
        return r.json(), {k["key"]: k for k in r.json()["kpis"]}
    bi_before, k0 = bi()
    assert list(k0) == ["total_revenue", "total_orders", "average_order_value", "low_stock_products"]
    assert all(k["decision"] and k["formula"] for k in k0.values())
    con = sqlite3.connect(tmp)
    db_rev, db_orders = con.execute("SELECT SUM(total), COUNT(*) FROM Orders WHERE status!='cancelled' AND payment_status='paid'").fetchone()
    db_low = con.execute("""SELECT COUNT(DISTINCT v.product_id) FROM Inventory i JOIN ProductVariants v ON v.variant_id=i.variant_id
                            WHERE i.stock_qty<=i.reorder_level""").fetchone()[0]
    con.close()
    assert k0["total_revenue"]["value"] == db_rev and k0["total_orders"]["value"] == db_orders
    assert k0["average_order_value"]["value"] == round(db_rev / db_orders) and k0["low_stock_products"]["value"] == db_low
    assert bi_before["trend"] and bi_before["products"] and bi_before["categories"] and bi_before["inventory_stores"]
    live = c.post("/api/orders", headers=buyer, json={"address": "Abay 1", "items": [{"variant_id": variant_id, "quantity": 1}]}).json()
    _, k1 = bi()
    assert k1["total_revenue"]["value"] == db_rev, "an unpaid checkout must not count as revenue"
    assert c.post(f"/api/orders/{live['order_id']}/pay", headers=buyer, json={"address": "Abay 1", "method": "card"}).status_code == 200
    bi_after, k2 = bi()
    assert k2["total_revenue"]["value"] == db_rev + live["total"] and k2["total_orders"]["value"] == db_orders + 1
    assert bi_after["data_version"] != bi_before["data_version"]
    bi_fy, kfy = bi("fy")
    assert bi_fy["start"] == A.P0 and kfy["total_revenue"]["change_pct"] is not None
    assert c.get("/api/bi/dashboard", headers=manager).json()["period"] == "fy"
    _, k12 = bi("12m")
    assert k12["total_revenue"]["change_pct"] is not None and k12["total_orders"]["value"] <= k2["total_orders"]["value"]

    # AI forecast: same model as forecast.py, validated against baselines, with purchasing guidance.
    fj = c.get("/api/ai/forecast", headers=manager).json()
    assert {f["horizon_week"] for f in fj["forecast"]} == {1, 2, 3, 4} and len(fj["total"]) == 4
    assert all(f["lower80"] <= f["forecast_units"] <= f["upper80"] for f in fj["forecast"])
    assert [h["horizon_weeks"] for h in fj["horizons"]] == [1, 2, 3, 4]
    assert fj["metrics"]["mae_model"] < fj["metrics"]["mae_naive"], fj["metrics"]
    assert {r["category"] for r in fj["recommendations"]} >= set(fj["categories"])
    assert all(r["action"] for r in fj["recommendations"])
    assert c.get("/api/ai/forecast", headers=customer_demo).status_code == 403
    assert c.post("/api/backup", headers=manager).status_code == 200
    assert c.get("/", headers=manager).status_code == 200

def test_access_control_and_logout():
    with TestClient(A.app) as c:
        def head(u, p):
            return {"Authorization": "Bearer " + c.post("/api/login", json={"username": u, "password": p}).json()["token"]}
        buyer = head("customer", "customer123")
        for path in ("/api/orders", "/api/kpis", "/api/audit", "/api/stock?variant_id=1", "/api/crm/segments", "/api/suppliers"):
            assert c.get(path, headers=buyer).status_code == 403, path
        assert c.get("/api/kpis", headers=head("store01", "store01")).status_code == 403
        assert c.post("/api/orders", headers=buyer, json={"variant_id": 1}).status_code == 422
        taken = c.get("/api/me", headers=buyer).json()["phone"]
        assert c.post("/api/register", json={"name": "Intruder", "phone": taken, "username": "intruder", "password": "password123"}).status_code == 409
        assert c.post("/api/logout", headers=buyer).status_code == 200
        assert c.get("/api/me", headers=buyer).status_code == 401


test_access_control_and_logout()
print("ALL INTEGRATION TESTS PASSED")
