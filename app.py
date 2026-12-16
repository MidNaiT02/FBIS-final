"""Qazaq Republic information system prototype (FastAPI + SQLite).
Run: pip install -r requirements.txt && uvicorn app:app --reload
All supplied business data and demo accounts are synthetic.
"""
from __future__ import annotations

import time
import hashlib
import hmac
import json
import os
import secrets
import shutil
import sqlite3
from datetime import datetime, timedelta
from typing import Optional

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.environ.get("QR_DB", os.path.join(BASE, "data", "qazaq_republic.db"))
# Keep a reproducible historical start while extending the reporting end through today.
# QR_P0 / QR_P1 can override the default reporting window for a fixed assessment period.
P0 = os.environ.get("QR_P0", "2025-12-01")
P1 = os.environ.get("QR_P1", (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d"))
app = FastAPI(title="Qazaq Republic Information System", version="2.1")

USERS = {
    "operator": dict(password="operator123", role="operator", store_id=None),
    "manager": dict(password="manager123", role="manager", store_id=None),
    **{f"store{i:02d}": dict(password=f"store{i:02d}", role="store", store_id=i) for i in range(1, 13)},
}
TOKENS: dict[str, dict] = {}
FAILS: dict[str, list] = {}
SESSION_SECONDS = 8 * 3600
NEXT = {"new": "packed", "packed": "shipped", "shipped": "delivered"}


def db():
    c = sqlite3.connect(DB, timeout=15)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    c.execute("PRAGMA busy_timeout=15000")
    return c


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def password_hash(password: str, salt: Optional[bytes] = None) -> str:
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 180_000)
    return f"pbkdf2_sha256${salt.hex()}${digest.hex()}"


def password_matches(password: str, encoded: str) -> bool:
    try:
        algorithm, salt_hex, digest_hex = encoded.split("$", 2)
        if algorithm != "pbkdf2_sha256":
            return False
        actual = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt_hex), 180_000)
        return hmac.compare_digest(actual.hex(), digest_hex)
    except (ValueError, TypeError):
        return False


def audit(c, user, action, detail):
    c.execute("INSERT INTO AuditLog(at,user,action,detail) VALUES(?,?,?,?)", (now(), user, action, detail))


def log_order_event(c, order_id, event, from_status, to_status, user, note=None):
    c.execute("INSERT INTO OrderStatusHistory(order_id,at,event,from_status,to_status,user,note) VALUES(?,?,?,?,?,?,?)",
              (order_id, now(), event, from_status, to_status, user, note))


def record_stock_movement(c, *, store_id, variant_id, movement_type, quantity_delta,
                          stock_before, stock_after, reference_type, reference_id, user):
    """Write a stock ledger row in the same transaction as its inventory update."""
    c.execute("""INSERT INTO InventoryMovements(
        store_id,variant_id,movement_type,quantity_delta,stock_before,stock_after,
        reference_type,reference_id,created_at,created_by)
        VALUES(?,?,?,?,?,?,?,?,?,?)""",
        (store_id, variant_id, movement_type, quantity_delta, stock_before, stock_after,
         reference_type, reference_id, now(), user))


def _seed_suppliers(c):
    supplier_names = [
        "Alatau Textile", "Nomad Garments", "Steppe Cotton", "Silk Road Apparel", "Aspan Fabrics",
        "Orda Manufacturing", "Khan Textile Group", "QazStyle Supply", "Central Asia Knits", "Astana Materials",
        "Arman Accessories", "Turan Stitching", "Zhetysu Textiles", "Caspian Apparel", "Altai Threads",
        "Barys Production", "Korkem Fabrics", "Dala Garment Partners", "Saryarka Supply", "Eurasia Fashion Materials",
    ]
    cities = ["Almaty", "Astana", "Shymkent", "Karaganda", "Aktobe", "Atyrau", "Pavlodar", "Oskemen"]
    for i, name in enumerate(supplier_names, 1):
        c.execute("""INSERT OR IGNORE INTO Suppliers(supplier_id,name,city,delivery_days,contact)
                     VALUES(?,?,?,?,?)""", (i, name, cities[(i - 1) % len(cities)], 2 + (i * 3) % 12, f"supplier{i:02d}@example.test"))
    products = c.execute("SELECT product_id, category FROM Products ORDER BY product_id").fetchall()
    for row in products:
        # Two alternate suppliers per product, with different lead times/cost assumptions.
        s1 = ((row["product_id"] - 1) % 20) + 1
        s2 = (s1 % 20) + 1
        product = c.execute("SELECT price FROM Products WHERE product_id=?", (row["product_id"],)).fetchone()
        base_cost = max(500, int(product["price"] * 0.48))
        c.execute("INSERT OR IGNORE INTO SupplierProducts(product_id,supplier_id,unit_cost) VALUES(?,?,?)", (row["product_id"], s1, base_cost))
        c.execute("INSERT OR IGNORE INTO SupplierProducts(product_id,supplier_id,unit_cost) VALUES(?,?,?)", (row["product_id"], s2, int(base_cost * 1.06)))


@app.on_event("startup")
def migrate():
    c = db()
    # Existing project migration: preserve existing historical rows and schema.
    order_cols = {r["name"] for r in c.execute("PRAGMA table_info(Orders)")}
    for name, ddl in {
        "packed_at": "TEXT", "payment_status": "TEXT NOT NULL DEFAULT 'paid'",
        "payment_method": "TEXT", "discount_amount": "INTEGER NOT NULL DEFAULT 0", "promo_code": "TEXT",
    }.items():
        if name not in order_cols:
            c.execute(f"ALTER TABLE Orders ADD COLUMN {name} {ddl}")
    c.execute("CREATE TABLE IF NOT EXISTS AuditLog(log_id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT, user TEXT, action TEXT, detail TEXT)")
    c.execute("""CREATE TABLE IF NOT EXISTS CustomerAccounts(
        account_id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT NOT NULL UNIQUE,
        password_hash TEXT NOT NULL, customer_id INTEGER NOT NULL UNIQUE REFERENCES Customers(customer_id),
        created_at TEXT NOT NULL)""")
    c.execute("""CREATE TABLE IF NOT EXISTS DeliveryDetails(
        order_id INTEGER PRIMARY KEY, recipient TEXT NOT NULL, phone TEXT NOT NULL, city TEXT NOT NULL, address TEXT NOT NULL)""")
    c.execute("""CREATE TABLE IF NOT EXISTS Suppliers(
        supplier_id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE, city TEXT NOT NULL,
        delivery_days INTEGER NOT NULL CHECK(delivery_days>0), contact TEXT, active INTEGER NOT NULL DEFAULT 1)""")
    c.execute("""CREATE TABLE IF NOT EXISTS SupplierProducts(
        supplier_id INTEGER NOT NULL REFERENCES Suppliers(supplier_id),
        product_id INTEGER NOT NULL REFERENCES Products(product_id), unit_cost INTEGER NOT NULL,
        PRIMARY KEY(supplier_id,product_id))""")
    c.execute("""CREATE TABLE IF NOT EXISTS PurchaseOrders(
        purchase_order_id INTEGER PRIMARY KEY AUTOINCREMENT, supplier_id INTEGER NOT NULL REFERENCES Suppliers(supplier_id),
        store_id INTEGER NOT NULL REFERENCES Stores(store_id), status TEXT NOT NULL DEFAULT 'ordered',
        created_at TEXT NOT NULL, expected_at TEXT NOT NULL, received_at TEXT)""")
    c.execute("""CREATE TABLE IF NOT EXISTS PurchaseOrderItems(
        purchase_item_id INTEGER PRIMARY KEY AUTOINCREMENT, purchase_order_id INTEGER NOT NULL REFERENCES PurchaseOrders(purchase_order_id),
        variant_id INTEGER NOT NULL REFERENCES ProductVariants(variant_id), quantity INTEGER NOT NULL CHECK(quantity>0), unit_cost INTEGER NOT NULL)""")
    c.execute("""CREATE TABLE IF NOT EXISTS Payments(
        payment_id INTEGER PRIMARY KEY AUTOINCREMENT, order_id INTEGER NOT NULL UNIQUE REFERENCES Orders(order_id),
        method TEXT NOT NULL, status TEXT NOT NULL, amount INTEGER NOT NULL, paid_at TEXT)""")
    c.execute("""CREATE TABLE IF NOT EXISTS InventoryMovements(
        movement_id INTEGER PRIMARY KEY AUTOINCREMENT,
        store_id INTEGER NOT NULL REFERENCES Stores(store_id),
        variant_id INTEGER NOT NULL REFERENCES ProductVariants(variant_id),
        movement_type TEXT NOT NULL CHECK(movement_type IN
            ('opening_balance','sale_reservation','order_cancellation','purchase_receipt','manual_adjustment')),
        quantity_delta INTEGER NOT NULL,
        stock_before INTEGER NOT NULL CHECK(stock_before>=0),
        stock_after INTEGER NOT NULL CHECK(stock_after>=0),
        reference_type TEXT NOT NULL,
        reference_id INTEGER,
        created_at TEXT NOT NULL,
        created_by TEXT NOT NULL,
        CHECK(quantity_delta=stock_after-stock_before))""")
    # Backfill one explicitly-labelled opening snapshot for every store/variant pair.
    # This establishes the ledger baseline without pretending to reconstruct missing history.
    if c.execute("SELECT COUNT(*) FROM InventoryMovements").fetchone()[0] == 0:
        c.execute("""INSERT INTO InventoryMovements(
            store_id,variant_id,movement_type,quantity_delta,stock_before,stock_after,
            reference_type,reference_id,created_at,created_by)
            SELECT store_id,variant_id,'opening_balance',stock_qty,0,stock_qty,
                   'opening_stock_snapshot',NULL,'2000-01-01 00:00:00','system'
            FROM Inventory""")
    # Indexes support common joins and management lookups as the sample grows.
    for statement in (
        "CREATE INDEX IF NOT EXISTS ix_orders_customer_created ON Orders(customer_id,created_at)",
        "CREATE INDEX IF NOT EXISTS ix_orders_status_payment_created ON Orders(status,payment_status,created_at)",
        "CREATE INDEX IF NOT EXISTS ix_orderitems_order ON OrderItems(order_id)",
        "CREATE INDEX IF NOT EXISTS ix_orderitems_variant ON OrderItems(variant_id)",
        "CREATE INDEX IF NOT EXISTS ix_variants_product ON ProductVariants(product_id)",
        "CREATE INDEX IF NOT EXISTS ix_inventory_variant_store ON Inventory(variant_id,store_id)",
        "CREATE INDEX IF NOT EXISTS ix_movements_store_variant_date ON InventoryMovements(store_id,variant_id,movement_id DESC)",
    ):
        c.execute(statement)
    # Defensive triggers also protect older databases whose original tables predate CHECK constraints.
    c.executescript("""
    CREATE TRIGGER IF NOT EXISTS trg_inventory_nonnegative_insert
    BEFORE INSERT ON Inventory WHEN NEW.stock_qty < 0 OR NEW.reorder_level < 0
    BEGIN SELECT RAISE(ABORT, 'inventory quantities cannot be negative'); END;
    CREATE TRIGGER IF NOT EXISTS trg_inventory_nonnegative_update
    BEFORE UPDATE OF stock_qty,reorder_level ON Inventory WHEN NEW.stock_qty < 0 OR NEW.reorder_level < 0
    BEGIN SELECT RAISE(ABORT, 'inventory quantities cannot be negative'); END;
    CREATE TRIGGER IF NOT EXISTS trg_orderitem_positive_insert
    BEFORE INSERT ON OrderItems WHEN NEW.quantity <= 0 OR NEW.unit_price < 0
    BEGIN SELECT RAISE(ABORT, 'order item quantity must be positive and price nonnegative'); END;
    CREATE TRIGGER IF NOT EXISTS trg_orderitem_positive_update
    BEFORE UPDATE OF quantity,unit_price ON OrderItems WHEN NEW.quantity <= 0 OR NEW.unit_price < 0
    BEGIN SELECT RAISE(ABORT, 'order item quantity must be positive and price nonnegative'); END;
    CREATE TRIGGER IF NOT EXISTS trg_product_price_nonnegative_insert
    BEFORE INSERT ON Products WHEN NEW.price < 0
    BEGIN SELECT RAISE(ABORT, 'product price cannot be negative'); END;
    CREATE TRIGGER IF NOT EXISTS trg_product_price_nonnegative_update
    BEFORE UPDATE OF price ON Products WHEN NEW.price < 0
    BEGIN SELECT RAISE(ABORT, 'product price cannot be negative'); END;
    CREATE TRIGGER IF NOT EXISTS trg_inventory_movements_no_update
    BEFORE UPDATE ON InventoryMovements
    BEGIN SELECT RAISE(ABORT, 'inventory movement history is append-only'); END;
    CREATE TRIGGER IF NOT EXISTS trg_inventory_movements_no_delete
    BEFORE DELETE ON InventoryMovements
    BEGIN SELECT RAISE(ABORT, 'inventory movement history is append-only'); END;
    """)
    # Enforce the original one-return-record-per-order-item rule on older databases.
    has_unique_return_key = False
    for idx in c.execute("PRAGMA index_list(Returns)").fetchall():
        if idx["unique"]:
            indexed = [r["name"] for r in c.execute(f'PRAGMA index_info("{idx["name"]}")').fetchall()]
            if indexed == ["order_item_id"]:
                has_unique_return_key = True
                break
    if not has_unique_return_key:
        c.execute("CREATE UNIQUE INDEX ux_returns_order_item_id ON Returns(order_item_id)")
    # Make the catalogue meet the exam's 20+ product-record requirement without altering old order history.
    extra_products = [
        (17, "Light Jacket", "Outerwear", 34900), (18, "Crew Socks", "Accessories", 3900),
        (19, "Everyday Backpack", "Accessories", 18900), (20, "Canvas Belt", "Accessories", 7900),
    ]
    for pid, name, category, price in extra_products:
        c.execute("INSERT OR IGNORE INTO Products(product_id,name,category,price) VALUES(?,?,?,?)", (pid, name, category, price))
    next_vid = c.execute("SELECT COALESCE(MAX(variant_id),0)+1 FROM ProductVariants").fetchone()[0]
    for pid, _, category, _ in extra_products:
        sizes = ["S", "M", "L", "XL"] if category == "Outerwear" else ["One size"]
        colours = ["Black", "White"] if category == "Outerwear" else ["Black", "Beige"]
        for size in sizes:
            for colour in colours:
                existing_variant = c.execute("SELECT variant_id FROM ProductVariants WHERE product_id=? AND size=? AND colour=?", (pid, size, colour)).fetchone()
                if existing_variant:
                    vid = existing_variant["variant_id"]
                else:
                    vid = next_vid
                    c.execute("INSERT INTO ProductVariants(variant_id,product_id,size,colour) VALUES(?,?,?,?)", (vid, pid, size, colour))
                    next_vid += 1
                for sid in range(1, 13):
                    c.execute("INSERT OR IGNORE INTO Inventory(store_id,variant_id,stock_qty,reorder_level) VALUES(?,?,?,3)", (sid, vid, 5 + ((pid + sid) % 5)))
    _seed_suppliers(c)
    # Catch inventory rows added by this migration after the original ledger snapshot.
    c.execute("""INSERT INTO InventoryMovements(
        store_id,variant_id,movement_type,quantity_delta,stock_before,stock_after,
        reference_type,reference_id,created_at,created_by)
        SELECT i.store_id,i.variant_id,'opening_balance',i.stock_qty,0,i.stock_qty,
               'opening_stock_snapshot',NULL,'2000-01-01 00:00:00','system'
        FROM Inventory i WHERE NOT EXISTS (
            SELECT 1 FROM InventoryMovements m
            WHERE m.store_id=i.store_id AND m.variant_id=i.variant_id)""")
    # Normalize legacy spelling so historical and new returns share one category.
    c.execute("UPDATE Returns SET reason='changed_mind' WHERE lower(trim(reason))='changed mind'")
    # Synthetic historical orders must not predate customer registration.
    c.execute("""UPDATE Customers SET created_at=(
        SELECT MIN(o.created_at) FROM Orders o WHERE o.customer_id=Customers.customer_id)
        WHERE EXISTS (SELECT 1 FROM Orders o WHERE o.customer_id=Customers.customer_id)
          AND datetime(created_at)>datetime((SELECT MIN(o.created_at) FROM Orders o WHERE o.customer_id=Customers.customer_id))""")
    # Cancelled historical orders are not paid sales; backfill the payment ledger consistently.
    c.execute("UPDATE Orders SET payment_status='refunded' WHERE status='cancelled' AND payment_status='paid'")
    c.execute("""UPDATE Payments SET
        status=(SELECT o.payment_status FROM Orders o WHERE o.order_id=Payments.order_id),
        amount=(SELECT o.total FROM Orders o WHERE o.order_id=Payments.order_id)
        WHERE order_id IN (SELECT order_id FROM Orders WHERE payment_status IN ('paid','refunded'))""")
    c.execute("""INSERT OR IGNORE INTO Payments(order_id,method,status,amount,paid_at)
        SELECT order_id,COALESCE(payment_method,'historical_import'),payment_status,total,
               CASE WHEN payment_status='paid' THEN created_at ELSE NULL END
        FROM Orders WHERE payment_status IN ('paid','refunded')""")
    # A sample customer account is convenient for a repeatable demonstration.
    customer = c.execute("SELECT customer_id FROM Customers ORDER BY customer_id LIMIT 1").fetchone()
    if customer:
        c.execute("INSERT OR IGNORE INTO CustomerAccounts(username,password_hash,customer_id,created_at) VALUES(?,?,?,?)",
                  ("customer", password_hash("customer123"), customer["customer_id"], now()))
    c.execute("""CREATE TABLE IF NOT EXISTS Promotions(
        promo_id INTEGER PRIMARY KEY AUTOINCREMENT, code TEXT NOT NULL UNIQUE, segment TEXT NOT NULL,
        discount_pct INTEGER NOT NULL CHECK(discount_pct BETWEEN 1 AND 50), active INTEGER NOT NULL DEFAULT 1)""")
    c.execute("INSERT OR IGNORE INTO Promotions(code,segment,discount_pct,active) VALUES('LOYAL10','VIP',10,1)")
    # Order history: one row per lifecycle event (created, payment, each status change, cancellation).
    c.execute("""CREATE TABLE IF NOT EXISTS OrderStatusHistory(
        history_id INTEGER PRIMARY KEY AUTOINCREMENT, order_id INTEGER NOT NULL REFERENCES Orders(order_id),
        at TEXT NOT NULL, event TEXT NOT NULL CHECK(event IN ('created','payment','status','cancelled')),
        from_status TEXT, to_status TEXT NOT NULL, user TEXT NOT NULL, note TEXT)""")
    c.execute("CREATE INDEX IF NOT EXISTS ix_status_history_order ON OrderStatusHistory(order_id,history_id)")
    c.commit()
    c.close()


def auth(authorization: Optional[str] = Header(None)):
    raw = (authorization or "").strip()
    tok = raw[7:] if raw.lower().startswith("bearer ") else ""
    if tok not in TOKENS or TOKENS[tok]["expires"] < time.time():
        TOKENS.pop(tok, None)
        raise HTTPException(401, "Please log in")
    return TOKENS[tok]


def need(user, *roles):
    if user["role"] not in roles:
        raise HTTPException(403, "Your role cannot do this")


class Login(BaseModel):
    username: str = Field(min_length=1, max_length=80)
    password: str = Field(min_length=1, max_length=200)


@app.post("/api/login")
def login(b: Login):
    recent = [t for t in FAILS.get(b.username, []) if time.time() - t < 300]
    if len(recent) >= 5:
        raise HTTPException(429, "Too many attempts. Try again in 5 minutes")
    u = USERS.get(b.username)
    if u and secrets.compare_digest(u["password"], b.password):
        user = dict(username=b.username, role=u["role"], store_id=u["store_id"], customer_id=None)
    else:
        c = db()
        account = c.execute("""SELECT ca.username,ca.password_hash,ca.customer_id,cu.name
                               FROM CustomerAccounts ca JOIN Customers cu ON cu.customer_id=ca.customer_id
                               WHERE ca.username=?""", (b.username,)).fetchone()
        c.close()
        if not account or not password_matches(b.password, account["password_hash"]):
            FAILS[b.username] = recent + [time.time()]
            raise HTTPException(401, "Wrong username or password")
        user = dict(username=account["username"], role="customer", store_id=None, customer_id=account["customer_id"])
    tok = secrets.token_urlsafe(32)
    FAILS.pop(b.username, None)
    TOKENS[tok] = dict(user, expires=time.time() + SESSION_SECONDS)
    group = user["role"] if user["role"] in ("customer", "manager") else "staff"
    return dict(role_group=group, token=tok, username=user["username"], role=user["role"], store_id=user["store_id"], customer_id=user["customer_id"])


@app.post("/api/logout")
def logout(authorization: Optional[str] = Header(None), u=Depends(auth)):
    TOKENS.pop(authorization.strip()[7:], None)
    return dict(ok=True)


@app.get("/api/me")
def me(u=Depends(auth)):
    need(u, "customer")
    c = db()
    row = dict(c.execute("SELECT name,phone,city FROM Customers WHERE customer_id=?", (u["customer_id"],)).fetchone())
    segment, _ = customer_segment(c, u["customer_id"])
    p = c.execute("SELECT MAX(discount_pct) FROM Promotions WHERE segment=? AND active=1", (segment,)).fetchone()[0]
    c.close()
    return dict(row, segment=segment, discount_pct=p or 0)


class Register(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    phone: str = Field(min_length=5, max_length=30)
    city: str = Field(default="Almaty", min_length=2, max_length=60)
    username: str = Field(min_length=3, max_length=40, pattern=r"^[A-Za-z0-9_.-]+$")
    password: str = Field(min_length=8, max_length=200)


@app.post("/api/register")
def register(b: Register):
    c = db()
    try:
        c.execute("BEGIN IMMEDIATE")
        existing = c.execute("SELECT customer_id FROM Customers WHERE phone=?", (b.phone,)).fetchone()
        if existing:
            raise sqlite3.IntegrityError("phone already belongs to a customer")
        cid = c.execute("INSERT INTO Customers(name,phone,city,created_at) VALUES(?,?,?,?)", (b.name, b.phone, b.city, now())).lastrowid
        c.execute("INSERT INTO CustomerAccounts(username,password_hash,customer_id,created_at) VALUES(?,?,?,?)",
                  (b.username, password_hash(b.password), cid, now()))
        audit(c, b.username, "customer_registered", f"customer {cid}")
        c.commit()
        return dict(ok=True, username=b.username)
    except sqlite3.IntegrityError:
        c.rollback()
        raise HTTPException(409, "Username is already in use or this phone already has an account")
    finally:
        c.close()


@app.get("/api/catalog")
def catalog(u=Depends(auth)):
    c = db()
    prods = [dict(r) for r in c.execute("SELECT product_id,name,category,price FROM Products ORDER BY category,name")]
    vars_ = [dict(r) for r in c.execute("SELECT variant_id,product_id,size,colour,(SELECT COALESCE(MAX(stock_qty),0) FROM Inventory i WHERE i.variant_id=ProductVariants.variant_id) AS available FROM ProductVariants ORDER BY product_id,variant_id")]
    c.close()
    return dict(products=prods, variants=vars_)


@app.get("/api/stock")
def stock(variant_id: int, u=Depends(auth)):
    need(u, "store", "manager", "operator")
    c = db()
    q = """SELECT s.store_id,s.name,s.city,i.stock_qty,i.reorder_level FROM Inventory i
           JOIN Stores s ON s.store_id=i.store_id WHERE i.variant_id=?"""
    args = [variant_id]
    if u["role"] == "store":
        q += " AND i.store_id=?"; args.append(u["store_id"])
    rows = [dict(r) for r in c.execute(q + " ORDER BY i.stock_qty DESC,s.store_id", args)]
    c.close()
    for r in rows:
        r["state"] = "out" if r["stock_qty"] == 0 else ("low" if r["stock_qty"] <= r["reorder_level"] else "ok")
    return rows


class CartLine(BaseModel):
    variant_id: int
    quantity: int = Field(ge=1, le=20)


class NewOrder(BaseModel):
    customer_name: Optional[str] = Field(default=None, min_length=2, max_length=100)
    phone: Optional[str] = Field(default=None, min_length=5, max_length=30)
    city: str = Field(default="Almaty", min_length=2, max_length=60)
    variant_id: Optional[int] = None
    quantity: int = Field(default=1, ge=1, le=20)
    address: Optional[str] = Field(default=None, min_length=5, max_length=200)
    items: list[CartLine] = Field(default_factory=list, max_length=20)


def customer_segment(c, customer_id):
    count = c.execute("SELECT COUNT(*) FROM Orders WHERE customer_id=? AND status='delivered'", (customer_id,)).fetchone()[0]
    return ("VIP" if count >= 3 else ("Regular" if count >= 2 else "New")), count


@app.post("/api/orders")
def create_order(b: NewOrder, u=Depends(auth)):
    need(u, "customer", "operator", "manager")
    lines = b.items or ([CartLine(variant_id=b.variant_id, quantity=b.quantity)] if b.variant_id else [])
    if not lines:
        raise HTTPException(422, "Add at least one item to the order")
    quantities: dict[int, int] = {}
    for line in lines:
        quantities[line.variant_id] = quantities.get(line.variant_id, 0) + line.quantity
    if any(q > 20 for q in quantities.values()):
        raise HTTPException(422, "Maximum quantity per variant is 20")
    c = db()
    try:
        c.execute("BEGIN IMMEDIATE")
        if u["role"] == "customer":
            cu = c.execute("SELECT customer_id,name,phone,city FROM Customers WHERE customer_id=?", (u["customer_id"],)).fetchone()
            cid, customer_name, phone = cu["customer_id"], cu["name"], cu["phone"]
            city = cu["city"]
            if not b.address:
                raise HTTPException(422, "Enter a delivery address")
        else:
            if not b.customer_name or not b.phone:
                raise HTTPException(422, "Customer name and phone are required for staff orders")
            cu = c.execute("SELECT customer_id FROM Customers WHERE phone=?", (b.phone,)).fetchone()
            if cu:
                cid = cu["customer_id"]
                c.execute("UPDATE Customers SET name=?,city=? WHERE customer_id=?", (b.customer_name, b.city, cid))
            else:
                cid = c.execute("INSERT INTO Customers(name,phone,city,created_at) VALUES(?,?,?,?)", (b.customer_name, b.phone, b.city, now())).lastrowid
            customer_name, phone, city = b.customer_name, b.phone, b.city
        details = {}
        for vid, qty in quantities.items():
            v = c.execute("""SELECT v.variant_id,v.product_id,v.size,v.colour,p.name,p.price
                             FROM ProductVariants v JOIN Products p ON p.product_id=v.product_id WHERE v.variant_id=?""", (vid,)).fetchone()
            if not v:
                raise HTTPException(404, f"Unknown product variant {vid}")
            details[vid] = dict(v)
        stores = c.execute("SELECT store_id,name,city FROM Stores ORDER BY store_id").fetchall()
        candidates = []
        for store in stores:
            available = True
            total_stock = 0
            stock_rows = {}
            for vid, qty in quantities.items():
                inv = c.execute("SELECT stock_qty,reorder_level FROM Inventory WHERE store_id=? AND variant_id=?", (store["store_id"], vid)).fetchone()
                if not inv or inv["stock_qty"] < qty:
                    available = False; break
                total_stock += inv["stock_qty"]
                stock_rows[vid] = dict(inv)
            if available:
                candidates.append((total_stock, store, stock_rows))
        if not candidates:
            raise HTTPException(409, "No single store has enough stock for the complete cart")
        _, best, stock_rows = max(candidates, key=lambda x: (x[0], x[1]["city"].casefold() == city.casefold(), -x[1]["store_id"]))
        subtotal = sum(details[vid]["price"] * qty for vid, qty in quantities.items())
        segment, delivered_count = customer_segment(c, cid)
        promo = c.execute("SELECT code,discount_pct FROM Promotions WHERE segment=? AND active=1 ORDER BY discount_pct DESC LIMIT 1", (segment,)).fetchone()
        discount_pct = promo["discount_pct"] if promo else 0
        discount = int(round(subtotal * discount_pct / 100))
        total = subtotal - discount
        pay_status = "pending" if u["role"] == "customer" else "paid"
        oid = c.execute("""INSERT INTO Orders(customer_id,channel,store_id,status,created_at,total,payment_status,discount_amount,promo_code)
                           VALUES(?,?,?,?,?,?,?,?,?)""", (cid, "online", best["store_id"], "new", now(), total, pay_status, discount, promo["code"] if promo else None)).lastrowid
        for vid, qty in quantities.items():
            v = details[vid]
            c.execute("INSERT INTO OrderItems(order_id,variant_id,quantity,unit_price) VALUES(?,?,?,?)", (oid, vid, qty, v["price"]))
            before = stock_rows[vid]["stock_qty"]
            left = before - qty
            c.execute("UPDATE Inventory SET stock_qty=? WHERE store_id=? AND variant_id=?", (left, best["store_id"], vid))
            record_stock_movement(c, store_id=best["store_id"], variant_id=vid,
                movement_type="sale_reservation", quantity_delta=-qty, stock_before=before,
                stock_after=left, reference_type="order", reference_id=oid, user=u["username"])
        if b.address:
            c.execute("INSERT INTO DeliveryDetails VALUES(?,?,?,?,?)", (oid, b.customer_name or customer_name, b.phone or phone, b.city if "city" in b.model_fields_set else city, b.address))
        log_order_event(c, oid, "created", None, "new", u["username"], f"assigned to store {best['store_id']}, payment {pay_status}")
        if pay_status == "paid":
            c.execute("INSERT INTO Payments(order_id,method,status,amount,paid_at) VALUES(?,?,?,?,?)", (oid, "staff_demo", "paid", total, now()))
            log_order_event(c, oid, "payment", "new", "new", u["username"], "staff order recorded as paid")
        audit(c, u["username"], "order_created", f"order {oid}, {len(quantities)} variant(s), store {best['store_id']}, total {total}, promo {promo['code'] if promo else 'none'}")
        c.commit()
        low_alerts = [vid for vid, qty in quantities.items() if stock_rows[vid]["stock_qty"] - qty <= stock_rows[vid]["reorder_level"]]
        return dict(order_id=oid, store=f"{best['name']} ({best['city']})", store_id=best["store_id"], total=total,
                    subtotal=subtotal, discount_amount=discount, promo_code=promo["code"] if promo else None,
                    payment_status=pay_status, segment=segment, stock_left=(next(iter(stock_rows.values()))["stock_qty"]-next(iter(quantities.values())) if len(quantities)==1 else {str(vid): stock_rows[vid]["stock_qty"]-qty for vid,qty in quantities.items()}),
                    stock_by_variant={str(vid): stock_rows[vid]["stock_qty"]-qty for vid,qty in quantities.items()},
                    low_stock_alert=bool(low_alerts), message=f"Order {oid} assigned to {best['name']}; {len(quantities)} product variant(s) reserved.")
    except HTTPException:
        c.rollback(); raise
    except Exception:
        c.rollback(); raise
    finally:
        c.close()


@app.get("/api/orders")
def orders(status: Optional[str] = None, u=Depends(auth)):
    need(u, "operator", "manager", "store")
    c = db()
    q = """WITH recent_orders AS (
        SELECT order_id FROM Orders WHERE channel='online'"""
    args = []
    if u["role"] == "store":
        q += " AND store_id=?"; args.append(u["store_id"])
    if status:
        q += " AND status=?"; args.append(status)
    q += """ ORDER BY order_id DESC LIMIT 100
    )
    SELECT o.order_id,o.status,o.payment_status,o.payment_method,o.created_at,o.packed_at,o.shipped_at,o.delivered_at,
        o.total,o.discount_amount,o.promo_code,o.store_id,d.address,d.city AS delivery_city,d.recipient,d.phone AS delivery_phone,
        s.name AS store,cu.name AS customer,cu.phone,
        oi.order_item_id,oi.quantity,p.name AS product,v.size,v.colour,
        (SELECT reason FROM Returns r WHERE r.order_item_id=oi.order_item_id) AS return_reason
        FROM Orders o JOIN recent_orders recent ON recent.order_id=o.order_id
        JOIN Stores s ON s.store_id=o.store_id JOIN Customers cu ON cu.customer_id=o.customer_id
        LEFT JOIN DeliveryDetails d ON d.order_id=o.order_id
        JOIN OrderItems oi ON oi.order_id=o.order_id JOIN ProductVariants v ON v.variant_id=oi.variant_id
        JOIN Products p ON p.product_id=v.product_id
        ORDER BY o.order_id DESC,oi.order_item_id"""
    grouped = {}
    try:
        for raw in c.execute(q, args):
            row = dict(raw)
            item = {key: row[key] for key in ("order_item_id", "product", "size", "colour", "quantity", "return_reason")}
            order = grouped.setdefault(row["order_id"], {
                key: value for key, value in row.items()
                if key not in {"order_item_id", "product", "size", "colour", "quantity", "return_reason"}
            })
            order.setdefault("items", []).append(item)
        return list(grouped.values())
    finally:
        c.close()


@app.get("/api/my/orders")
def my_orders(u=Depends(auth)):
    need(u, "customer")
    c = db()
    rows = [dict(r) for r in c.execute("""SELECT o.order_id,o.status,o.payment_status,o.payment_method,o.created_at,o.packed_at,o.shipped_at,o.delivered_at,
        o.total,o.discount_amount,o.promo_code,o.channel,s.store_id AS store_id,s.name AS store,s.city AS store_city,d.address,d.city AS delivery_city,d.recipient,
        oi.order_item_id,(SELECT reason FROM Returns r WHERE r.order_item_id=oi.order_item_id) AS return_reason,
        p.name AS product,v.size,v.colour,oi.quantity
        FROM Orders o JOIN Stores s ON s.store_id=o.store_id JOIN OrderItems oi ON oi.order_id=o.order_id
        JOIN ProductVariants v ON v.variant_id=oi.variant_id JOIN Products p ON p.product_id=v.product_id
        LEFT JOIN DeliveryDetails d ON d.order_id=o.order_id
        WHERE o.customer_id=? AND o.order_id IN (
            SELECT order_id FROM Orders WHERE customer_id=? ORDER BY order_id DESC LIMIT 50
        ) ORDER BY o.order_id DESC,oi.order_item_id""", (u["customer_id"], u["customer_id"]))]
    c.close()
    return rows


class Payment(BaseModel):
    method: str = Field(default="card", pattern="^(card|wallet)$")


@app.post("/api/orders/{oid}/pay")
def pay_order(oid: int, b: Payment, u=Depends(auth)):
    need(u, "customer")
    c = db()
    try:
        c.execute("BEGIN IMMEDIATE")
        order = c.execute("SELECT * FROM Orders WHERE order_id=? AND customer_id=? AND channel='online'", (oid, u["customer_id"])).fetchone()
        if not order:
            raise HTTPException(404, "Order not found")
        if order["payment_status"] == "paid":
            raise HTTPException(409, "This order is already paid")
        if order["status"] == "cancelled":
            raise HTTPException(409, "Cancelled orders cannot be paid")
        c.execute("UPDATE Orders SET payment_status='paid',payment_method=? WHERE order_id=?", (b.method, oid))
        c.execute("INSERT INTO Payments(order_id,method,status,amount,paid_at) VALUES(?,?,?,?,?)", (oid, b.method, "paid", order["total"], now()))
        log_order_event(c, oid, "payment", order["status"], order["status"], u["username"], f"test payment by {b.method}")
        audit(c, u["username"], "test_payment_paid", f"order {oid}, {b.method}, {order['total']} KZT")
        c.commit()
        return dict(ok=True, order_id=oid, payment_status="paid", method=b.method, mode="SIMULATED — no real money charged")
    except HTTPException:
        c.rollback(); raise
    finally:
        c.close()


class Status(BaseModel):
    status: str = Field(pattern="^(packed|shipped|delivered|cancelled)$")


@app.patch("/api/orders/{oid}/status")
def set_status(oid: int, b: Status, u=Depends(auth)):
    need(u, "store", "manager")
    c = db()
    try:
        c.execute("BEGIN IMMEDIATE")
        o = c.execute("SELECT * FROM Orders WHERE order_id=? AND channel='online'", (oid,)).fetchone()
        if not o:
            raise HTTPException(404, "Order not found")
        if u["role"] == "store" and o["store_id"] != u["store_id"]:
            raise HTTPException(403, "This order belongs to another store")
        if b.status != "cancelled" and o["payment_status"] != "paid":
            raise HTTPException(409, "Payment is pending; the customer must pay before fulfilment")
        if b.status == "cancelled":
            if o["status"] not in ("new", "packed"):
                raise HTTPException(409, "Only new or packed orders can be cancelled")
            for it in c.execute("SELECT variant_id,quantity FROM OrderItems WHERE order_id=?", (oid,)).fetchall():
                current = c.execute("SELECT stock_qty FROM Inventory WHERE store_id=? AND variant_id=?", (o["store_id"], it["variant_id"])).fetchone()
                if current is None:
                    raise HTTPException(409, "Inventory record is missing; cannot safely restore stock")
                before = current["stock_qty"]
                after = before + it["quantity"]
                c.execute("UPDATE Inventory SET stock_qty=? WHERE store_id=? AND variant_id=?", (after, o["store_id"], it["variant_id"]))
                record_stock_movement(c, store_id=o["store_id"], variant_id=it["variant_id"],
                    movement_type="order_cancellation", quantity_delta=it["quantity"], stock_before=before,
                    stock_after=after, reference_type="order", reference_id=oid, user=u["username"])
            if o["payment_status"] == "paid":
                c.execute("UPDATE Payments SET status='refunded' WHERE order_id=?", (oid,))
                c.execute("UPDATE Orders SET status='cancelled',payment_status='refunded' WHERE order_id=?", (oid,))
                audit(c, u["username"], "payment_refunded", f"order {oid}; simulated refund recorded")
            else:
                c.execute("UPDATE Orders SET status='cancelled',payment_status='cancelled' WHERE order_id=?", (oid,))
        else:
            if NEXT.get(o["status"]) != b.status:
                raise HTTPException(409, f"Order is '{o['status']}'; next step is '{NEXT.get(o['status'])}'")
            col = {"packed": "packed_at", "shipped": "shipped_at", "delivered": "delivered_at"}[b.status]
            c.execute(f"UPDATE Orders SET status=?,{col}=? WHERE order_id=?", (b.status, now(), oid))
        log_order_event(c, oid, "cancelled" if b.status == "cancelled" else "status", o["status"], b.status, u["username"],
                        "stock restored" if b.status == "cancelled" else None)
        audit(c, u["username"], "status", f"order {oid}: {o['status']} -> {b.status}")
        c.commit()
        return dict(order_id=oid, status=b.status)
    except HTTPException:
        c.rollback(); raise
    finally:
        c.close()


@app.get("/api/orders/{oid}/history")
def order_history(oid: int, u=Depends(auth)):
    need(u, "store", "manager", "operator", "customer")
    c = db()
    try:
        o = c.execute("SELECT order_id,customer_id,store_id,status,created_at,packed_at,shipped_at,delivered_at FROM Orders WHERE order_id=? AND channel='online'", (oid,)).fetchone()
        if not o:
            raise HTTPException(404, "Order not found")
        if u["role"] == "store" and o["store_id"] != u["store_id"]:
            raise HTTPException(403, "This order belongs to another store")
        if u["role"] == "customer" and o["customer_id"] != u["customer_id"]:
            raise HTTPException(404, "Order not found")
        rows = [dict(r) for r in c.execute("SELECT at,event,from_status,to_status,user,note FROM OrderStatusHistory WHERE order_id=? ORDER BY history_id", (oid,))]
        if not rows:  # historical orders created before the history table: rebuild from lifecycle timestamps
            rows = [dict(at=o[k], event="created" if k == "created_at" else "status", from_status=None, to_status=st, user="legacy", note="reconstructed from timestamps")
                    for k, st in (("created_at", "new"), ("packed_at", "packed"), ("shipped_at", "shipped"), ("delivered_at", "delivered")) if o[k]]
        if u["role"] == "customer":
            rows = [{k: v for k, v in r.items() if k != "user"} for r in rows]
        return dict(order_id=oid, current_status=o["status"], history=rows)
    finally:
        c.close()


class Ret(BaseModel):
    order_item_id: int
    reason: str = Field(pattern="^(size|defect|changed_mind|other)$")


@app.post("/api/returns")
def add_return(b: Ret, u=Depends(auth)):
    need(u, "customer", "store", "manager")
    c = db()
    try:
        it = c.execute("SELECT o.status,o.store_id,o.customer_id FROM OrderItems oi JOIN Orders o ON o.order_id=oi.order_id WHERE oi.order_item_id=?", (b.order_item_id,)).fetchone()
        if not it:
            raise HTTPException(404, "Order item not found")
        if u["role"] == "store" and it["store_id"] != u["store_id"]:
            raise HTTPException(403, "Other store")
        if u["role"] == "customer" and it["customer_id"] != u["customer_id"]:
            raise HTTPException(403, "This item belongs to another customer")
        if it["status"] != "delivered":
            raise HTTPException(409, "Only delivered items can be returned")
        rid = c.execute("INSERT INTO Returns(order_item_id,reason,returned_at) VALUES(?,?,?)", (b.order_item_id, b.reason, now())).lastrowid
        audit(c, u["username"], "return", f"item {b.order_item_id}: {b.reason}")
        c.commit()
        return dict(return_id=rid)
    except sqlite3.IntegrityError:
        c.rollback(); raise HTTPException(409, "Return already recorded for this order item")
    finally:
        c.close()


@app.get("/api/low-stock")
def low_stock(u=Depends(auth)):
    need(u, "store", "manager", "operator")
    c = db()
    q = """SELECT s.name AS store,s.city,p.name AS product,p.product_id,v.size,v.colour,i.variant_id,i.store_id,
        i.stock_qty,i.reorder_level,
        (SELECT sp.supplier_id FROM SupplierProducts sp JOIN Suppliers su ON su.supplier_id=sp.supplier_id
         WHERE sp.product_id=p.product_id AND su.active=1
         ORDER BY su.delivery_days,sp.unit_cost,su.supplier_id LIMIT 1) AS supplier_id,
        (SELECT su.name FROM SupplierProducts sp JOIN Suppliers su ON su.supplier_id=sp.supplier_id
         WHERE sp.product_id=p.product_id AND su.active=1
         ORDER BY su.delivery_days,sp.unit_cost,su.supplier_id LIMIT 1) AS suggested_supplier,
        (SELECT su.delivery_days FROM SupplierProducts sp JOIN Suppliers su ON su.supplier_id=sp.supplier_id
         WHERE sp.product_id=p.product_id AND su.active=1
         ORDER BY su.delivery_days,sp.unit_cost,su.supplier_id LIMIT 1) AS delivery_days,
        MAX(i.reorder_level*2-i.stock_qty,i.reorder_level) AS suggested_reorder_qty
        FROM Inventory i JOIN Stores s ON s.store_id=i.store_id
        JOIN ProductVariants v ON v.variant_id=i.variant_id
        JOIN Products p ON p.product_id=v.product_id
        WHERE i.stock_qty<=i.reorder_level"""
    args = []
    if u["role"] == "store":
        q += " AND i.store_id=?"; args.append(u["store_id"])
    q += " ORDER BY i.stock_qty,s.name,p.name,v.size,v.colour"
    rows = [dict(r) for r in c.execute(q, args)]
    c.close()
    return rows


class Restock(BaseModel):
    variant_id: int
    stock_qty: int = Field(ge=0, le=1000)


@app.put("/api/stock")
def set_stock(b: Restock, u=Depends(auth)):
    need(u, "store")
    c = db()
    try:
        c.execute("BEGIN IMMEDIATE")
        row = c.execute("SELECT stock_qty FROM Inventory WHERE store_id=? AND variant_id=?", (u["store_id"], b.variant_id)).fetchone()
        if row is None:
            raise HTTPException(404, "Variant not stocked in your store")
        before = row["stock_qty"]
        delta = b.stock_qty - before
        c.execute("UPDATE Inventory SET stock_qty=? WHERE store_id=? AND variant_id=?", (b.stock_qty, u["store_id"], b.variant_id))
        record_stock_movement(c, store_id=u["store_id"], variant_id=b.variant_id,
            movement_type="manual_adjustment", quantity_delta=delta, stock_before=before,
            stock_after=b.stock_qty, reference_type="manual_adjustment", reference_id=None, user=u["username"])
        audit(c, u["username"], "stock_set", f"variant {b.variant_id}: {before} -> {b.stock_qty}")
        c.commit()
        return dict(ok=True, previous_stock=before, stock_qty=b.stock_qty, quantity_delta=delta)
    except HTTPException:
        c.rollback(); raise
    finally:
        c.close()


@app.get("/api/erp/summary")
def erp_summary(u=Depends(auth)):
    """Live ERP totals; unlike the historical BI KPIs, this view includes today's transactions."""
    need(u, "manager", "operator")
    c = db()
    try:
        sales = c.execute("""SELECT
            COALESCE(SUM(CASE WHEN payment_status='paid' AND status!='cancelled' THEN total ELSE 0 END),0) AS paid_sales_total,
            COALESCE(SUM(CASE WHEN payment_status='pending' AND status!='cancelled' THEN total ELSE 0 END),0) AS pending_checkout_value,
            COUNT(CASE WHEN status!='cancelled' THEN 1 END) AS active_orders,
            COUNT(CASE WHEN payment_status='paid' AND status!='cancelled' THEN 1 END) AS paid_orders
            FROM Orders""").fetchone()
        stock = c.execute("""SELECT COALESCE(SUM(i.stock_qty),0) AS units_on_hand,
            COALESCE(SUM(i.stock_qty*p.price),0) AS retail_stock_value,
            COUNT(*) AS stocked_variants,
            SUM(CASE WHEN i.stock_qty<=i.reorder_level THEN 1 ELSE 0 END) AS low_stock_rows
            FROM Inventory i JOIN ProductVariants v ON v.variant_id=i.variant_id
            JOIN Products p ON p.product_id=v.product_id""").fetchone()
        return {**dict(sales), **dict(stock),
                "currency": "KZT", "sales_definition": "Paid, non-cancelled orders; all-time operational total",
                "stock_value_definition": "Estimated retail value at current catalogue prices, not supplier cost"}
    finally:
        c.close()


@app.get("/api/inventory/movements")
def inventory_movements(limit: int = 25, variant_id: Optional[int] = None, u=Depends(auth)):
    need(u, "manager", "operator", "store")
    limit = max(1, min(limit, 100))
    c = db()
    try:
        query = """SELECT m.movement_id,m.created_at,m.movement_type,m.quantity_delta,
            m.stock_before,m.stock_after,m.reference_type,m.reference_id,m.created_by,
            s.name AS store,p.name AS product,v.size,v.colour
            FROM InventoryMovements m JOIN Stores s ON s.store_id=m.store_id
            JOIN ProductVariants v ON v.variant_id=m.variant_id
            JOIN Products p ON p.product_id=v.product_id WHERE 1=1"""
        args = []
        if variant_id is not None:
            query += " AND m.variant_id=?"; args.append(variant_id)
        if u["role"] == "store":
            query += " AND m.store_id=?"; args.append(u["store_id"])
        query += " ORDER BY m.movement_id DESC LIMIT ?"; args.append(limit)
        return [dict(row) for row in c.execute(query, args)]
    finally:
        c.close()


@app.get("/api/suppliers")
def suppliers(u=Depends(auth)):
    need(u, "manager", "operator", "store")
    c = db()
    rows = [dict(r) for r in c.execute("""SELECT s.supplier_id,s.name,s.city,s.delivery_days,s.contact,COUNT(sp.product_id) AS product_count
        FROM Suppliers s LEFT JOIN SupplierProducts sp ON sp.supplier_id=s.supplier_id WHERE s.active=1
        GROUP BY s.supplier_id ORDER BY s.delivery_days,s.name""")]
    c.close()
    return rows


@app.get("/api/reorder-suggestions")
def reorder_suggestions(u=Depends(auth)):
    need(u, "manager", "operator", "store")
    return low_stock(u)


class POLine(BaseModel):
    variant_id: int
    quantity: int = Field(ge=1, le=1000)


class PurchaseOrderCreate(BaseModel):
    supplier_id: int
    store_id: Optional[int] = None
    variant_id: Optional[int] = None      # single-line form (kept for compatibility)
    quantity: Optional[int] = Field(default=None, ge=1, le=1000)
    items: Optional[list[POLine]] = Field(default=None, max_length=50)   # multi-line form, one supplier


@app.post("/api/purchase-orders")
def create_purchase_order(b: PurchaseOrderCreate, u=Depends(auth)):
    need(u, "manager", "store")
    lines = b.items or ([POLine(variant_id=b.variant_id, quantity=b.quantity)] if b.variant_id and b.quantity else [])
    if not lines:
        raise HTTPException(422, "Add at least one item (variant_id and quantity, or items[])")
    merged: dict[int, int] = {}
    for ln in lines:
        merged[ln.variant_id] = merged.get(ln.variant_id, 0) + ln.quantity
    if any(q > 1000 for q in merged.values()):
        raise HTTPException(422, "Maximum quantity per variant is 1000")
    store_id = u["store_id"] if u["role"] == "store" else (b.store_id or 1)
    c = db()
    try:
        if not c.execute("SELECT 1 FROM Stores WHERE store_id=?", (store_id,)).fetchone():
            raise HTTPException(404, "Store not found")
        sup = c.execute("SELECT delivery_days FROM Suppliers WHERE supplier_id=? AND active=1", (b.supplier_id,)).fetchone()
        if not sup:
            raise HTTPException(400, "Supplier not found or inactive")
        costs = {}
        for vid in merged:
            sp = c.execute("""SELECT sp.unit_cost FROM SupplierProducts sp JOIN ProductVariants v ON v.product_id=sp.product_id
                              WHERE sp.supplier_id=? AND v.variant_id=?""", (b.supplier_id, vid)).fetchone()
            if not sp:
                raise HTTPException(400, f"Selected supplier does not supply variant {vid}")
            costs[vid] = sp["unit_cost"]
        c.execute("BEGIN IMMEDIATE")
        expected = (datetime.now() + timedelta(days=sup["delivery_days"])).strftime("%Y-%m-%d")
        poid = c.execute("INSERT INTO PurchaseOrders(supplier_id,store_id,status,created_at,expected_at) VALUES(?,?,?,?,?)",
                         (b.supplier_id, store_id, "ordered", now(), expected)).lastrowid
        for vid, qty in merged.items():
            c.execute("INSERT INTO PurchaseOrderItems(purchase_order_id,variant_id,quantity,unit_cost) VALUES(?,?,?,?)",
                      (poid, vid, qty, costs[vid]))
        total = sum(costs[v] * q for v, q in merged.items())
        audit(c, u["username"], "purchase_order_created", f"PO {poid}, supplier {b.supplier_id}, store {store_id}, " +
              ", ".join(f"variant {v} x{q}" for v, q in merged.items()))
        c.commit()
        return dict(purchase_order_id=poid, status="ordered", expected_at=expected, estimated_cost=total, lines=len(merged))
    except HTTPException:
        c.rollback(); raise
    finally:
        c.close()


@app.get("/api/purchase-orders")
def list_purchase_orders(u=Depends(auth)):
    need(u, "manager", "store")
    c = db()
    q = """SELECT po.purchase_order_id,po.status,po.created_at,po.expected_at,po.received_at,s.name AS supplier,st.name AS store,
        p.name AS product,v.size,v.colour,poi.quantity,poi.unit_cost,poi.quantity*poi.unit_cost AS line_total
        FROM PurchaseOrders po JOIN Suppliers s ON s.supplier_id=po.supplier_id JOIN Stores st ON st.store_id=po.store_id
        JOIN PurchaseOrderItems poi ON poi.purchase_order_id=po.purchase_order_id JOIN ProductVariants v ON v.variant_id=poi.variant_id
        JOIN Products p ON p.product_id=v.product_id"""
    args = []
    if u["role"] == "store":
        q += " WHERE po.store_id=?"; args.append(u["store_id"])
    q += " ORDER BY po.purchase_order_id DESC,poi.purchase_item_id"
    grouped = {}
    for raw in c.execute(q, args):
        row = dict(raw)
        item = {key: row[key] for key in ("product", "size", "colour", "quantity", "unit_cost", "line_total")}
        po = grouped.setdefault(row["purchase_order_id"], {
            key: value for key, value in row.items()
            if key not in {"product", "size", "colour", "quantity", "unit_cost", "line_total"}
        })
        po.setdefault("items", []).append(item)
        po["total_quantity"] = po.get("total_quantity", 0) + item["quantity"]
        po["total_cost"] = po.get("total_cost", 0) + item["line_total"]
    c.close()
    return list(grouped.values())


@app.patch("/api/purchase-orders/{poid}/receive")
def receive_purchase_order(poid: int, u=Depends(auth)):
    need(u, "manager", "store")
    c = db()
    try:
        c.execute("BEGIN IMMEDIATE")
        po = c.execute("SELECT * FROM PurchaseOrders WHERE purchase_order_id=?", (poid,)).fetchone()
        if not po:
            raise HTTPException(404, "Purchase order not found")
        if u["role"] == "store" and po["store_id"] != u["store_id"]:
            raise HTTPException(403, "This purchase order belongs to another store")
        if po["status"] != "ordered":
            raise HTTPException(409, "Only ordered purchase orders can be received")
        for item in c.execute("SELECT variant_id,quantity FROM PurchaseOrderItems WHERE purchase_order_id=?", (poid,)).fetchall():
            current = c.execute("SELECT stock_qty FROM Inventory WHERE store_id=? AND variant_id=?", (po["store_id"], item["variant_id"])).fetchone()
            if current is None:
                raise HTTPException(409, "Inventory record is missing; cannot receive this purchase order")
            before = current["stock_qty"]
            after = before + item["quantity"]
            c.execute("UPDATE Inventory SET stock_qty=? WHERE store_id=? AND variant_id=?", (after, po["store_id"], item["variant_id"]))
            record_stock_movement(c, store_id=po["store_id"], variant_id=item["variant_id"],
                movement_type="purchase_receipt", quantity_delta=item["quantity"], stock_before=before,
                stock_after=after, reference_type="purchase_order", reference_id=poid, user=u["username"])
        c.execute("UPDATE PurchaseOrders SET status='received',received_at=? WHERE purchase_order_id=?", (now(), poid))
        audit(c, u["username"], "purchase_order_received", f"PO {poid}; stock replenished")
        c.commit()
        return dict(ok=True, purchase_order_id=poid, status="received")
    except HTTPException:
        c.rollback(); raise
    finally:
        c.close()


@app.get("/api/crm/segments")
def crm_segments(u=Depends(auth)):
    need(u, "manager", "operator")
    c = db()
    # Segment totals are calculated across all customers before limiting the visible list.
    segment_rows = c.execute("""WITH customer_orders AS (
        SELECT cu.customer_id,COUNT(DISTINCT CASE WHEN o.status='delivered' THEN o.order_id END) AS delivered_orders
        FROM Customers cu LEFT JOIN Orders o ON o.customer_id=cu.customer_id
        GROUP BY cu.customer_id
    )
    SELECT CASE WHEN delivered_orders>=3 THEN 'VIP'
                WHEN delivered_orders>=2 THEN 'Regular' ELSE 'New' END AS segment,
           COUNT(*) AS customer_count
    FROM customer_orders GROUP BY segment""").fetchall()
    summary = {segment: 0 for segment in ("VIP", "Regular", "New")}
    summary.update({r["segment"]: r["customer_count"] for r in segment_rows})
    rows = [dict(r) for r in c.execute("""SELECT cu.customer_id,cu.name,cu.phone,cu.city,COUNT(DISTINCT CASE WHEN o.status='delivered' THEN o.order_id END) AS delivered_orders,
        COALESCE(SUM(CASE WHEN o.status='delivered' THEN o.total ELSE 0 END),0) AS lifetime_value,
        CASE WHEN COUNT(DISTINCT CASE WHEN o.status='delivered' THEN o.order_id END)>=3 THEN 'VIP'
             WHEN COUNT(DISTINCT CASE WHEN o.status='delivered' THEN o.order_id END)>=2 THEN 'Regular' ELSE 'New' END AS segment
        FROM Customers cu LEFT JOIN Orders o ON o.customer_id=cu.customer_id GROUP BY cu.customer_id ORDER BY lifetime_value DESC,cu.customer_id LIMIT 100""")]
    promo = dict(c.execute("SELECT code,segment,discount_pct FROM Promotions WHERE active=1 ORDER BY discount_pct DESC LIMIT 1").fetchone())
    c.close()
    return dict(summary=summary, promotion=promo, customers=rows, customer_list_limit=100)


@app.get("/api/customers/{customer_id}/history")
def customer_history(customer_id: int, u=Depends(auth)):
    need(u, "manager", "operator", "store")
    c = db()
    query = """SELECT o.order_id,o.status,o.created_at,o.total,o.discount_amount,o.promo_code,s.name AS store,
        GROUP_CONCAT(p.name || ' x' || oi.quantity, ', ') AS items
        FROM Orders o JOIN Stores s ON s.store_id=o.store_id JOIN OrderItems oi ON oi.order_id=o.order_id
        JOIN ProductVariants v ON v.variant_id=oi.variant_id JOIN Products p ON p.product_id=v.product_id
        WHERE o.customer_id=?"""
    args = [customer_id]
    if u["role"] == "store":
        query += " AND o.store_id=?"; args.append(u["store_id"])
    query += " GROUP BY o.order_id ORDER BY o.order_id DESC LIMIT 100"
    rows = [dict(r) for r in c.execute(query, args)]
    c.close()
    return rows


@app.get("/api/ai/forecast")
def ai_forecast(u=Depends(auth)):
    """Build category demand from current delivered order lines in the shared SQLite database."""
    need(u, "manager", "operator")
    try:
        import numpy as np
        from sklearn.linear_model import Ridge
        from datetime import date

        c = db()
        demand_rows = c.execute("""SELECT date(o.created_at,'weekday 0','-6 days') AS week_start,
            p.category,SUM(oi.quantity) AS units
            FROM Orders o JOIN OrderItems oi ON oi.order_id=o.order_id
            JOIN ProductVariants v ON v.variant_id=oi.variant_id
            JOIN Products p ON p.product_id=v.product_id
            WHERE o.status='delivered'
            GROUP BY week_start,p.category ORDER BY week_start""").fetchall()
        categories = [r["category"] for r in c.execute("SELECT DISTINCT category FROM Products ORDER BY category")]
        c.close()
        if not demand_rows:
            raise HTTPException(503, "No delivered order history is available for forecasting")
        first = date.fromisoformat(demand_rows[0]["week_start"])
        last = date.fromisoformat(demand_rows[-1]["week_start"])
        weeks, cursor = [], first
        while cursor <= last:
            weeks.append(cursor.isoformat())
            cursor += timedelta(days=7)
        if len(weeks) < 70:
            raise HTTPException(503, f"At least 70 complete weeks are required; found {len(weeks)}")
        by_week = {week: {category: 0.0 for category in categories} for week in weeks}
        for row in demand_rows:
            if row["week_start"] in by_week and row["category"] in by_week[row["week_start"]]:
                by_week[row["week_start"]][row["category"]] = float(row["units"])
        n = len(weeks)

        def scale_at(values, origin):
            # Scale is calculated only from observations available at this origin.
            return max(float(np.mean(values[:origin + 1])), 1.0)

        def feature(values, origin, horizon, scale):
            target = origin + horizon
            seasonal_index = target - 52
            week_no = (target % 52) + 1
            return [
                values[origin] / scale,
                values[origin - 1] / scale,
                float(np.mean(values[origin - 3:origin + 1])) / scale,
                values[seasonal_index] / scale,
                float(np.sin(2 * np.pi * week_no / 52)),
                float(np.cos(2 * np.pi * week_no / 52)),
            ]

        forecasts, model_errors, baseline_errors = [], [], []
        for category in categories:
            values = [by_week[w][category] for w in weeks]
            horizon = 4
            # Rolling-origin validation: each test prediction is trained only on
            # observations whose target week is no later than that forecast origin.
            test_origins = list(range(n - 8 - horizon, n - horizon))
            if not test_origins:
                raise HTTPException(503, f"Insufficient validation history for {category}")
            for origin in test_origins:
                train_origins = list(range(52, origin - horizon + 1))
                if len(train_origins) < 8:
                    raise HTTPException(503, f"Insufficient training history for {category}")
                train_scales = [scale_at(values, train_origin) for train_origin in train_origins]
                x_train = np.asarray([
                    feature(values, train_origin, horizon, train_scale)
                    for train_origin, train_scale in zip(train_origins, train_scales)
                ])
                y_train = np.asarray([
                    values[train_origin + horizon] / train_scale
                    for train_origin, train_scale in zip(train_origins, train_scales)
                ])
                model = Ridge(alpha=1.0).fit(x_train, y_train)
                forecast_scale = scale_at(values, origin)
                predicted = max(0.0, float(model.predict(
                    np.asarray([feature(values, origin, horizon, forecast_scale)]))[0] * forecast_scale))
                actual = values[origin + horizon]
                seasonal_baseline = values[origin + horizon - 52]
                model_errors.append(abs(actual - predicted))
                baseline_errors.append(abs(actual - seasonal_baseline))

            # Final forecasts use every historical training origin and separate models
            # for each displayed horizon. No future observations enter any feature.
            for horizon in range(1, 5):
                origins = list(range(52, n - horizon))
                scales = [scale_at(values, origin) for origin in origins]
                x_all = np.asarray([
                    feature(values, origin, horizon, scale)
                    for origin, scale in zip(origins, scales)
                ])
                y_all = np.asarray([
                    values[origin + horizon] / scale
                    for origin, scale in zip(origins, scales)
                ])
                direct_model = Ridge(alpha=1.0).fit(x_all, y_all)
                final_scale = scale_at(values, n - 1)
                prediction = max(0, int(round(float(direct_model.predict(
                    np.asarray([feature(values, n - 1, horizon, final_scale)]))[0] * final_scale))))
                forecasts.append(dict(category=category, horizon_week=horizon, forecast_units=prediction))

        mae_model = round(float(np.mean(model_errors)), 2) if model_errors else None
        mae_naive = round(float(np.mean(baseline_errors)), 2) if baseline_errors else None
        improvement = round(100 * (mae_naive - mae_model) / mae_naive, 1) if mae_naive else None
        return dict(
            model="Ridge regression (direct 1–4 week horizons)",
            training_weeks=n,
            validation_training_weeks=n - 8,
            history_weeks=n,
            history_through=weeks[-1],
            history_source="SQLite Orders + OrderItems",
            horizon_weeks=4,
            metrics=dict(horizon_weeks=4, test_weeks=8,
                         validation_method="rolling-origin; each model sees only data available at its forecast origin",
                         mae_model=mae_model, mae_naive=mae_naive, improvement=improvement,
                         baseline="seasonal naive (same week last year)"),
            forecast=forecasts,
            note="Forecasts are recalculated from delivered order lines in the shared database, including newly delivered orders. The final model uses all available history. Validation is rolling-origin over the final eight target weeks and compares each four-week forecast with a seasonal-naive baseline. An improvement is not assumed; a negative value means the baseline performed better.",
        )
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(500, f"Forecast could not be calculated: {exc}")


@app.get("/api/kpis")
def kpis(u=Depends(auth)):
    need(u, "manager")
    c = db(); w = f"created_at>='{P0}' AND created_at<'{P1}'"
    one = lambda s: c.execute(s).fetchone()
    h = one(f"SELECT COUNT(*) n,ROUND(AVG((julianday(shipped_at)-julianday(created_at))*24),2) a FROM Orders WHERE channel='online' AND shipped_at IS NOT NULL AND {w}")
    share = one(f"SELECT ROUND(100.0*SUM(CASE WHEN channel='online' THEN total END)/NULLIF(SUM(total),0),1) s,SUM(total) t,SUM(CASE WHEN channel='online' THEN total END) o FROM Orders WHERE status='delivered' AND {w}")
    inv = one("SELECT ROUND(100.0*SUM(stock_qty=0)/COUNT(*),1) so,SUM(stock_qty<=reorder_level) low FROM Inventory")
    ret = one(f"""SELECT ROUND(100.0*COUNT(DISTINCT r.order_item_id)/NULLIF(COUNT(DISTINCT oi.order_item_id),0),1) rr
                  FROM OrderItems oi JOIN Orders o ON o.order_id=oi.order_id LEFT JOIN Returns r ON r.order_item_id=oi.order_item_id
                  WHERE o.status='delivered' AND o.{w}""")
    rep = one(f"SELECT ROUND(100.0*SUM(n>1)/COUNT(*),1) r FROM (SELECT COUNT(*) n FROM Orders WHERE status='delivered' AND {w} GROUP BY customer_id)")
    months = [dict(r) for r in c.execute(f"""SELECT strftime('%Y-%m',created_at) month,ROUND(100.0*SUM(CASE WHEN channel='online' THEN total END)/NULLIF(SUM(total),0),1) share
                 FROM Orders WHERE status='delivered' AND {w} GROUP BY month ORDER BY month""")]
    stores = [dict(r) for r in c.execute("""SELECT s.name store,s.city,COUNT(*) low,SUM(i.stock_qty=0) zero FROM Inventory i JOIN Stores s ON s.store_id=i.store_id
                 WHERE i.stock_qty<=i.reorder_level GROUP BY s.store_id ORDER BY low DESC LIMIT 5""")]
    top = [dict(r) for r in c.execute(f"""SELECT p.name product,SUM(oi.quantity*oi.unit_price) revenue FROM OrderItems oi JOIN Orders o ON o.order_id=oi.order_id
                 JOIN ProductVariants v ON v.variant_id=oi.variant_id JOIN Products p ON p.product_id=v.product_id WHERE o.status='delivered' AND o.{w}
                 GROUP BY p.name ORDER BY revenue DESC LIMIT 5""")]
    openo = one("SELECT COUNT(*) n FROM Orders WHERE channel='online' AND status IN ('new','packed','shipped')")
    result = dict(period=f"{P0} to {P1}", online_share=share["s"], target=20, online_revenue=share["o"], total_revenue=share["t"], avg_hours=h["a"], shipped_orders=h["n"],
        stockout_rate=inv["so"], low_rows=inv["low"], return_rate=ret["rr"],
        return_rate_definition="returned delivered order-item lines / all delivered order-item lines",
        repeat_rate=rep["r"], open_online_orders=openo["n"], months=months, worst_stores=stores, top_products=top)
    c.close()
    return result


@app.get("/api/audit")
def audit_log(u=Depends(auth)):
    need(u, "manager")
    c = db(); rows = [dict(r) for r in c.execute("SELECT at,user,action,detail FROM AuditLog ORDER BY log_id DESC LIMIT 50")]; c.close()
    return rows


@app.post("/api/backup")
def backup(u=Depends(auth)):
    need(u, "manager")
    os.makedirs(os.path.join(BASE, "backups"), exist_ok=True)
    dst = os.path.join(BASE, "backups", f"qazaq_republic_{datetime.now():%Y%m%d_%H%M%S}.db")
    src = db(); out = sqlite3.connect(dst)
    try:
        src.backup(out)
    finally:
        out.close(); src.close()
    return dict(file=os.path.basename(dst))


app.mount("/static", StaticFiles(directory=os.path.join(BASE, "static")), name="static")


@app.get("/")
def index():
    return FileResponse(os.path.join(BASE, "static", "index.html"))


@app.get("/robots.txt", response_class=PlainTextResponse)
def robots_txt():
    # Keep API and operational endpoints out of search-engine indexing.
    return "User-agent: *\nAllow: /$\nDisallow: /api/\nAllow: /static/\nSitemap: /sitemap.xml\n"


@app.get("/sitemap.xml")
def sitemap_xml(request: Request):
    # Use the incoming host so deployments do not need a hard-coded domain.
    base = str(request.base_url).rstrip("/")
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
        f'<url><loc>{base}/</loc><changefreq>weekly</changefreq></url>'
        '</urlset>'
    )
    return Response(content=xml, media_type="application/xml")
