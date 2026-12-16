"""Qazaq Republic information system prototype (FastAPI + SQLite).
Run: pip install -r requirements.txt && uvicorn app:app --reload
All supplied business data and demo accounts are synthetic.
"""
from __future__ import annotations

import base64
import time
import hashlib
import hmac
import json
import os
import secrets
import shutil
import sqlite3
import urllib.parse
from datetime import datetime, timedelta
from typing import Optional, Literal
from contextlib import closing

from fastapi import Depends, FastAPI, Header, HTTPException, Request, Query
from fastapi.responses import FileResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
import crm as crm_policy

BASE = os.path.dirname(os.path.abspath(__file__))
_BUNDLED_DB = os.path.join(BASE, "data", "qazaq_republic.db")


def _resolve_db_path() -> str:
    if os.environ.get("QR_DB"):
        return os.environ["QR_DB"]
    if os.environ.get("VERCEL") or not os.access(os.path.dirname(_BUNDLED_DB), os.W_OK):
        tmp_db = "/tmp/qazaq_republic.db"
        if not os.path.exists(tmp_db) and os.path.exists(_BUNDLED_DB):
            shutil.copy2(_BUNDLED_DB, tmp_db)
        return tmp_db
    return _BUNDLED_DB


DB = _resolve_db_path()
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
REVOKED_TOKENS: set[str] = set()
SESSION_SECRET = os.environ.get("QR_SESSION_SECRET", "qr-fbis-demo-signing-key-v1").encode()
FAILS: dict[str, list] = {}
SESSION_SECONDS = 8 * 3600
NEXT = {"new": "packed", "packed": "shipped", "shipped": "delivered"}


def _sign_token(payload: dict) -> str:
    raw = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode()
    body = base64.urlsafe_b64encode(raw).decode().rstrip("=")
    sig = hmac.new(SESSION_SECRET, body.encode(), hashlib.sha256).hexdigest()
    return f"{body}.{sig}"


def _verify_token(tok: str) -> Optional[dict]:
    if "." not in tok or tok in REVOKED_TOKENS:
        return None
    try:
        body, sig = tok.rsplit(".", 1)
        expected = hmac.new(SESSION_SECRET, body.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, expected):
            return None
        padded = body + "=" * (-len(body) % 4)
        payload = json.loads(base64.urlsafe_b64decode(padded.encode()).decode())
        if payload.get("expires", 0) < time.time():
            return None
        return payload
    except Exception:
        return None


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
    if not tok or tok in REVOKED_TOKENS:
        raise HTTPException(401, "Please log in")
    session = TOKENS.get(tok) or _verify_token(tok)
    if not session or session.get("expires", 0) < time.time():
        TOKENS.pop(tok, None)
        raise HTTPException(401, "Please log in")
    return session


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
    session_payload = dict(user, expires=time.time() + SESSION_SECONDS, jti=secrets.token_hex(8))
    tok = _sign_token(session_payload)
    FAILS.pop(b.username, None)
    TOKENS[tok] = session_payload
    group = user["role"] if user["role"] in ("customer", "manager") else "staff"
    return dict(role_group=group, token=tok, username=user["username"], role=user["role"], store_id=user["store_id"], customer_id=user["customer_id"])


@app.post("/api/logout")
def logout(authorization: Optional[str] = Header(None), u=Depends(auth)):
    tok = (authorization or "").strip()[7:]
    TOKENS.pop(tok, None)
    if tok:
        REVOKED_TOKENS.add(tok)
    return dict(ok=True)


@app.get("/api/me")
def me(u=Depends(auth)):
    need(u, "customer")
    with closing(db()) as c:
        c.execute("BEGIN")
        row = dict(c.execute("SELECT name,phone,city FROM Customers WHERE customer_id=?", (u["customer_id"],)).fetchone())
        price = crm_policy.pricing(c, u["customer_id"], 0)
        return dict(row, segment=price["segment"], delivered_orders=price["delivered_orders"],
                    discount_pct=price["discount_pct"], promotion=price["promotion"])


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
        existing = crm_policy.matching_customer(c, b.phone)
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
    promo_code: Optional[str] = Field(default=None, max_length=32)


def customer_segment(c, customer_id):
    return crm_policy.customer_segment(c, customer_id)


def cart_quantities(b):
    lines = b.items or ([CartLine(variant_id=b.variant_id, quantity=b.quantity)] if b.variant_id else [])
    if not lines:
        raise HTTPException(422, "Add at least one item to the order")
    quantities = {}
    for line in lines:
        quantities[line.variant_id] = quantities.get(line.variant_id, 0) + line.quantity
    if any(q > 20 for q in quantities.values()):
        raise HTTPException(422, "Maximum quantity per variant is 20")
    return quantities


@app.post("/api/checkout/preview")
def preview(b: NewOrder, u=Depends(auth)):
    """Read-only quote; identity, prices and eligibility are rechecked when ordering."""
    need(u, "customer", "operator", "manager")
    quantities = cart_quantities(b)
    with closing(db()) as c:
        c.execute("BEGIN")
        if u["role"] == "customer":
            cid = u["customer_id"]  # recipient fields never control loyalty
        else:
            customer = crm_policy.staff_customer(c, b.customer_name, b.phone)
            cid = customer["customer_id"] if customer else None
        subtotal = 0
        for vid, qty in quantities.items():
            row = c.execute("SELECT p.price FROM ProductVariants v JOIN Products p USING(product_id) WHERE v.variant_id=?", (vid,)).fetchone()
            if not row:
                raise HTTPException(404, f"Unknown product variant {vid}")
            subtotal += row["price"] * qty
        return crm_policy.pricing(c, cid, subtotal, b.promo_code)


@app.post("/api/orders")
def create_order(b: NewOrder, u=Depends(auth)):
    need(u, "customer", "operator", "manager")
    quantities = cart_quantities(b)
    c = db()
    try:
        c.execute("BEGIN IMMEDIATE")
        if u["role"] == "customer":
            cu = c.execute("SELECT customer_id,name,phone,city FROM Customers WHERE customer_id=?", (u["customer_id"],)).fetchone()
            cid, customer_name, phone = cu["customer_id"], cu["name"], cu["phone"]
            city = b.city if "city" in b.model_fields_set else cu["city"]
            if not b.address:
                raise HTTPException(422, "Enter a delivery address")
        else:
            cu = crm_policy.staff_customer(c, b.customer_name, b.phone)
            if cu:
                cid = cu["customer_id"]
                customer_name, phone = cu["name"], cu["phone"]
            else:
                customer_name, phone = b.customer_name.strip(), b.phone.strip()
                cid = c.execute("INSERT INTO Customers(name,phone,city,created_at) VALUES(?,?,?,?)",
                                (customer_name, phone, b.city, now())).lastrowid
            city = b.city
        details = {}
        for vid, qty in quantities.items():
            v = c.execute("""SELECT v.variant_id,v.product_id,v.size,v.colour,p.name,p.price
                             FROM ProductVariants v JOIN Products p ON p.product_id=v.product_id WHERE v.variant_id=?""", (vid,)).fetchone()
            if not v:
                raise HTTPException(404, f"Unknown product variant {vid}")
            details[vid] = dict(v)
        subtotal = sum(details[vid]["price"] * qty for vid, qty in quantities.items())
        price = crm_policy.pricing(c, cid, subtotal, b.promo_code)
        segment, promo, discount, total = (price[k] for k in ("segment", "promotion", "discount_amount", "total"))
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
        _, best, stock_rows = max(candidates, key=lambda x: (x[1]["city"].casefold() == city.casefold(), x[0], -x[1]["store_id"]))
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
                    payment_status=pay_status, segment=segment, customer_id=cid, discount_pct=price["discount_pct"], stock_left=(next(iter(stock_rows.values()))["stock_qty"]-next(iter(quantities.values())) if len(quantities)==1 else {str(vid): stock_rows[vid]["stock_qty"]-qty for vid,qty in quantities.items()}),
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
    q = """SELECT o.order_id,o.status,o.payment_status,o.payment_method,o.created_at,o.packed_at,o.shipped_at,o.delivered_at,
        o.total,o.discount_amount,o.promo_code,o.store_id,d.address,d.city AS delivery_city,d.recipient,d.phone AS delivery_phone,s.name AS store,cu.name AS customer,cu.phone,
        oi.order_item_id,oi.quantity,p.name AS product,v.size,v.colour,
        (SELECT reason FROM Returns r WHERE r.order_item_id=oi.order_item_id) AS return_reason
        FROM Orders o JOIN Stores s ON s.store_id=o.store_id JOIN Customers cu ON cu.customer_id=o.customer_id
        LEFT JOIN DeliveryDetails d ON d.order_id=o.order_id
        JOIN OrderItems oi ON oi.order_id=o.order_id JOIN ProductVariants v ON v.variant_id=oi.variant_id JOIN Products p ON p.product_id=v.product_id
        WHERE o.channel='online'"""
    args = []
    if u["role"] == "store":
        q += " AND o.store_id=?"; args.append(u["store_id"])
    if status:
        q += " AND o.status=?"; args.append(status)
    q += " ORDER BY o.order_id DESC,oi.order_item_id"
    grouped = {}
    for raw in c.execute(q, args):
        row = dict(raw)
        item = {key: row[key] for key in ("order_item_id", "product", "size", "colour", "quantity", "return_reason")}
        order = grouped.setdefault(row["order_id"], {
            key: value for key, value in row.items()
            if key not in {"order_item_id", "product", "size", "colour", "quantity", "return_reason"}
        })
        order.setdefault("items", []).append(item)
    c.close()
    return list(grouped.values())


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
        WHERE o.customer_id=? ORDER BY o.order_id DESC,oi.order_item_id LIMIT 200""", (u["customer_id"],))]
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
    need(u, "customer", "store", "manager", "operator")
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


def crm_profiles(c):
    # Aggregate once per order; ranking is global and includes ties at the cutoff.
    end = datetime.now().date() + timedelta(days=1)
    start = end - timedelta(days=365)
    rows = c.execute("""WITH customer_orders AS (
        SELECT cu.customer_id,cu.name,cu.phone,cu.city,cu.created_at,
               COUNT(o.order_id) AS delivered_orders, COALESCE(SUM(o.total),0) AS lifetime_value,
               MAX(COALESCE(o.delivered_at,o.created_at)) AS last_purchase,
               COUNT(CASE WHEN COALESCE(o.delivered_at,o.created_at)>=?
                           AND COALESCE(o.delivered_at,o.created_at)<? THEN 1 END) AS orders_365d
        FROM Customers cu LEFT JOIN Orders o ON o.customer_id=cu.customer_id AND o.status='delivered'
        GROUP BY cu.customer_id),
        ranked AS (SELECT *,RANK() OVER(ORDER BY lifetime_value DESC) AS r,
            SUM(CASE WHEN lifetime_value>0 THEN 1 ELSE 0 END) OVER() AS buyers FROM customer_orders)
        SELECT customer_id,name,phone,city,created_at,delivered_orders,lifetime_value,last_purchase,orders_365d,
               (lifetime_value>0 AND r<=(buyers+9)/10) AS valuable
        FROM ranked ORDER BY lifetime_value DESC,customer_id""", (start.isoformat(), end.isoformat()))
    return [crm_policy.annotate(r) for r in rows]


@app.get("/api/crm/segments")
def crm_segments(q: str = Query("", max_length=100),
                 segment: Optional[Literal["New", "Regular", "VIP"]] = None,
                 repeat_only: bool = False, valuable_only: bool = False,
                 offset: int = Query(0, ge=0), limit: int = Query(100, ge=1, le=100),
                 u=Depends(auth)):
    need(u, "manager", "operator")
    with closing(db()) as c:
        c.execute("BEGIN")
        profiles = crm_profiles(c)
        # WITH customer_orders AS aggregates all customers before selecting the page.
        summary = {tier: sum(p["segment"] == tier for p in profiles) for tier in ("VIP","Regular","New")}
        key = q.strip().casefold()
        number = crm_policy.phone_digits(key) if all(ch in "0123456789 +-()" for ch in key) else ""
        matches = [p for p in profiles
                   if (not segment or p["segment"] == segment)
                   and (not repeat_only or p["repeat"]) and (not valuable_only or p["valuable"])
                   and (not key or key == str(p["customer_id"]) or key in (p["name"] or "").casefold()
                        or (number and number in crm_policy.phone_digits(p["phone"])))]
        offset = min(offset, ((len(matches)-1)//limit)*limit) if matches else 0
        offers = {tier: crm_policy.promotion(c, tier) for tier in summary}
        for p in matches[offset:offset+limit]:
            p["promotion"] = offers[p["segment"]]
        return dict(summary=summary, promotion=offers["VIP"], total=len(profiles),
                    repeat=sum(p["repeat"] for p in profiles), valuable=sum(p["valuable"] for p in profiles),
                    customers=matches[offset:offset+limit], matches=len(matches), offset=offset,
                    customer_list_limit=limit)


@app.get("/api/customers/{customer_id}/history")
def customer_history(customer_id: int, u=Depends(auth)):
    need(u, "manager", "operator", "store")
    with closing(db()) as c:
        return crm_history(c, customer_id, u)


def crm_history(c, customer_id, u):
    query = """SELECT o.order_id,o.status,o.payment_status,o.created_at,o.delivered_at,o.channel,o.total,
        o.total+o.discount_amount AS subtotal,o.discount_amount,o.promo_code,s.name AS store,
        GROUP_CONCAT(p.name || ' ' || v.size || '/' || v.colour || ' ×' || oi.quantity ||
            CASE WHEN r.reason IS NOT NULL THEN ' (return: ' || r.reason || ')' ELSE '' END, ', ') AS items
        FROM Orders o JOIN Stores s ON s.store_id=o.store_id JOIN OrderItems oi ON oi.order_id=o.order_id
        JOIN ProductVariants v ON v.variant_id=oi.variant_id JOIN Products p ON p.product_id=v.product_id
        LEFT JOIN Returns r ON r.order_item_id=oi.order_item_id WHERE o.customer_id=?"""
    args = [customer_id]
    if u["role"] == "store":
        query += " AND o.store_id=?"; args.append(u["store_id"])
    query += " GROUP BY o.order_id ORDER BY o.order_id DESC"
    return [dict(r) for r in c.execute(query,args)]


@app.get("/api/crm/customers/{customer_id}")
def crm_profile(customer_id: int, u=Depends(auth)):
    need(u, "manager", "operator")
    with closing(db()) as c:
        c.execute("BEGIN")
        profile = next((p for p in crm_profiles(c) if p["customer_id"] == customer_id), None)
        if profile is None:
            raise HTTPException(404, "Customer not found")
        profile["promotion"] = crm_policy.promotion(c, profile["segment"])
        profile["orders"] = crm_history(c, customer_id, u)
        return profile


_FORECAST_CACHE: dict = {}


def _demand_signature(c):
    """Changes whenever an order line is added, cancelled or edited, so the model retrains only when demand data changes."""
    r = c.execute("""SELECT COUNT(*) n, COALESCE(SUM(oi.quantity),0) q, COALESCE(MAX(o.order_id),0) m, MAX(o.created_at) d
        FROM OrderItems oi JOIN Orders o ON o.order_id=oi.order_id WHERE o.status!='cancelled'""").fetchone()
    return (r["n"], r["q"], r["m"], r["d"], datetime.now().date().isoformat())


def _warm_forecast_cache():
    """Train the forecast once in the background at start-up so the first AI screen opens instantly.

    The database is opened read-only (it is never created or locked for writing) and closed as soon as
    the weekly demand is loaded; training then runs on the in-memory copy.
    """
    try:
        import forecast as F
        uri = "file:" + urllib.parse.quote(os.path.abspath(DB).replace(os.sep, "/")) + "?mode=ro"
        c = sqlite3.connect(uri, uri=True, timeout=15)
        c.row_factory = sqlite3.Row
        try:
            key = _demand_signature(c)
            prepared = F.load_weekly_demand(c)
        finally:
            c.close()
        if _FORECAST_CACHE.get("key") != key:
            _FORECAST_CACHE.update(key=key, result=F.run(prepared=prepared), trained_at=now())
    except Exception:
        pass   # the endpoint will retry and report any error to the user


@app.on_event("startup")
def warm_forecast_cache():
    # Registered after migrate(), so it trains on the migrated database without delaying start-up.
    import threading
    threading.Thread(target=_warm_forecast_cache, name="forecast-warmup", daemon=True).start()


def _forecast_model(c):
    import forecast as F
    key = _demand_signature(c)
    if _FORECAST_CACHE.get("key") != key:
        _FORECAST_CACHE.update(key=key, result=F.run(c), trained_at=now())
    return _FORECAST_CACHE["result"], _FORECAST_CACHE["trained_at"]


def _purchasing_recommendations(c, res):
    """Turn the category forecast into purchasing guidance using live stock and open purchase orders."""
    stock = {r["category"]: dict(r) for r in c.execute("""SELECT p.category, SUM(i.stock_qty) on_hand, SUM(i.reorder_level) min_stock,
        SUM(i.stock_qty<=i.reorder_level) low_positions, SUM(i.stock_qty=0) zero_positions,
        SUM(CASE WHEN i.stock_qty<=i.reorder_level THEN MAX(i.reorder_level*2-i.stock_qty,i.reorder_level) ELSE 0 END) store_reorder_units
        FROM Inventory i JOIN ProductVariants v ON v.variant_id=i.variant_id JOIN Products p ON p.product_id=v.product_id
        GROUP BY p.category""")}
    on_order = {r["category"]: r["units"] for r in c.execute("""SELECT p.category, SUM(pi.quantity) units
        FROM PurchaseOrderItems pi JOIN PurchaseOrders po ON po.purchase_order_id=pi.purchase_order_id
        JOIN ProductVariants v ON v.variant_id=pi.variant_id JOIN Products p ON p.product_id=v.product_id
        WHERE po.status='ordered' GROUP BY p.category""")}
    lead = {r["category"]: r["days"] for r in c.execute("""SELECT p.category, ROUND(MIN(s.delivery_days)) days
        FROM SupplierProducts sp JOIN Suppliers s ON s.supplier_id=sp.supplier_id AND s.active=1
        JOIN Products p ON p.product_id=sp.product_id GROUP BY p.category""")}
    weekly = res["weekly"]
    out = []
    for cat in sorted(set(stock) | set(res["categories"])):
        st = stock.get(cat, dict(on_hand=0, min_stock=0, low_positions=0, zero_positions=0, store_reorder_units=0))
        rows = [r for r in res["forecast"] if r["category"] == cat]
        base = dict(category=cat, on_hand=st["on_hand"], min_stock=st["min_stock"], low_positions=st["low_positions"],
                    zero_positions=st["zero_positions"], store_reorder_units=st["store_reorder_units"],
                    on_order=on_order.get(cat, 0), supplier_lead_days=lead.get(cat))
        if not rows:
            out.append(dict(base, forecast_4w=None, action="No forecast",
                            reason="No sales history yet (new category). Plan purchases manually until about a year of weekly sales is available."))
            continue
        f4 = sum(r["forecast_units"] for r in rows); hi4 = sum(r["upper80"] for r in rows)
        last4 = int(weekly[cat].iloc[-4:].sum()); ly4 = sum(r["same_week_last_year"] for r in rows)
        trend = round(100 * (f4 - last4) / last4, 1) if last4 else None
        free = st["on_hand"] - st["min_stock"]
        gap = max(0, hi4 - free - base["on_order"])
        cover = round(st["on_hand"] / (f4 / 4), 1) if f4 else None
        if gap > 0:
            action, reason = "Reorder now", f"High-scenario demand ({hi4} units) exceeds stock above minimum plus open POs; buy about {gap} units."
        elif trend is not None and trend >= 10:
            action, reason = "Prepare extra stock", (f"Demand is expected to rise {trend}% vs the last 4 weeks. Replenish the {st['low_positions']} low "
                                                      f"store positions ({st['store_reorder_units']} units) before the peak.")
        elif trend is not None and trend <= -10:
            action, reason = "Slow purchasing", f"Demand is expected to fall {abs(trend)}% vs the last 4 weeks; avoid new bulk orders and use promotions for slow stock."
        else:
            action, reason = "Maintain plan", f"Demand is stable. Replenish only the {st['low_positions']} low store positions ({st['store_reorder_units']} units)."
        out.append(dict(base, forecast_4w=f4, upper80_4w=hi4, last_4_weeks=last4, same_weeks_last_year=ly4, trend_pct=trend,
                        yoy_pct=round(100 * (f4 - ly4) / ly4, 1) if ly4 else None, weeks_of_cover=cover,
                        stock_above_minimum=free, purchase_gap=gap, action=action, reason=reason))
    return out


@app.get("/api/ai/forecast")
def ai_forecast(u=Depends(auth)):
    """Four-week category demand forecast (Ridge regression) trained on live SQLite order history.

    The same code (forecast.py) produces the hold-out validation, so the metrics shown
    describe the model that produced the numbers."""
    need(u, "manager", "operator")
    c = db()
    try:
        res, trained_at = _forecast_model(c)
        # Catalogue categories without any sales history (e.g. a newly listed category) are returned
        # explicitly with has_history=False instead of being silently dropped or guessed.
        catalogue = [r[0] for r in c.execute("SELECT DISTINCT category FROM Products ORDER BY category")]
        no_history = [cat for cat in catalogue if cat not in res["categories"]]
        forecast_rows = [dict(r, has_history=True) for r in res["forecast"]] + [
            dict(category=cat, horizon_week=t["horizon_week"], week_start=t["week_start"], forecast_units=0,
                 lower80=0, upper80=0, same_week_last_year=0, has_history=False)
            for cat in no_history for t in res["total"]]
        return dict(model="Ridge regression", features=["lag 1 week", "lag 2 weeks", "4-week moving average",
                    "same week last year", "week-of-year seasonality (sin/cos)", "category"],
                    training_weeks=res["metrics"]["weeks"], history_weeks=res["metrics"]["weeks"],
                    history_through=res["data_through"], history_source="SQLite Orders + OrderItems",
                    horizon_weeks=4, data_through=res["data_through"],
                    excluded_recent_weeks=res["info"]["excluded_recent_weeks"], trained_at=trained_at,
                    categories=res["categories"], categories_without_history=no_history,
                    metrics=dict(res["metrics"], horizon_weeks=4), horizons=res["horizons"],
                    forecast=forecast_rows, total=res["total"],
                    history=res["history"], coefficients=res["coefficients"],
                    recommendations=_purchasing_recommendations(c, res),
                    note="Forecast is an estimate from historical simulated order data, not a guaranteed sales target. "
                         "The shaded range is an 80% interval: about 1 week in 5 can fall outside it.")
    except ValueError as exc:
        raise HTTPException(503, str(exc))
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(500, f"Forecast could not be calculated: {exc}")
    finally:
        c.close()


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


# --------------------------------------------------------------------------------------------
# BI dashboard (owner: Bakhramov Abdulaziz). Every number is calculated from the shared SQLite
# database on each request, so a new paid order, a cancellation or a stock change is visible on
# the next refresh.
# --------------------------------------------------------------------------------------------
COMPLETED_SALE = "o.status!='cancelled' AND o.payment_status='paid'"
# "fy" = the reporting year used in the written analysis and the presentation: it starts at P0 and runs to the
# latest order, so it shows the same figures as the slides plus any order placed during the live demo.
BI_PERIODS = {"fy": "report-year", "all": None, "12m": 365, "90d": 90, "30d": 30}
KPI_DEFINITIONS = {
    "total_revenue": dict(label="Total revenue", unit="KZT",
        formula="SUM(order total after discounts) for completed sales: paid and not cancelled",
        decision="Evaluate financial performance: compare with the previous period and with the sales plan."),
    "total_orders": dict(label="Total orders", unit="orders",
        formula="COUNT of completed customer orders (paid, not cancelled)",
        decision="Evaluate business activity: plan store staffing, fulfilment capacity and marketing reach."),
    "average_order_value": dict(label="Average order value", unit="KZT",
        formula="Total revenue / total orders",
        decision="Improve pricing and promotions: bundles or free-delivery thresholds raise AOV; discounts that lower it need a volume gain."),
    "low_stock_products": dict(label="Low-stock products", unit="products",
        formula="Products with at least one store size/colour at or below its minimum (reorder) level",
        decision="Prioritise replenishment: create purchase orders for the products with the most low or empty store positions first."),
}


def _bi_window(c, period):
    if period not in BI_PERIODS:
        raise HTTPException(422, f"period must be one of {', '.join(BI_PERIODS)}")
    last = c.execute("SELECT MAX(created_at) FROM Orders").fetchone()[0]
    end = (datetime.strptime(last[:10], "%Y-%m-%d") if last else datetime.now()) + timedelta(days=1)
    days = BI_PERIODS[period]
    if period == "fy":
        start = datetime.strptime(P0, "%Y-%m-%d")
        end = max(end, start + timedelta(days=1))
        prev = start.replace(year=start.year - 1)
        return P0, end.strftime("%Y-%m-%d"), prev.strftime("%Y-%m-%d"), P0
    if days is None:
        first = c.execute("SELECT MIN(created_at) FROM Orders").fetchone()[0] or now()
        return first[:10], end.strftime("%Y-%m-%d"), None, None
    start = end - timedelta(days=days)
    return start.strftime("%Y-%m-%d"), end.strftime("%Y-%m-%d"), (start - timedelta(days=days)).strftime("%Y-%m-%d"), start.strftime("%Y-%m-%d")


def _sales_totals(c, start, end):
    r = c.execute(f"""SELECT COALESCE(SUM(o.total),0) revenue, COUNT(*) orders FROM Orders o
        WHERE {COMPLETED_SALE} AND o.created_at>=? AND o.created_at<?""", (start, end)).fetchone()
    aov = round(r["revenue"] / r["orders"]) if r["orders"] else 0
    return dict(total_revenue=r["revenue"], total_orders=r["orders"], average_order_value=aov)


def _change(cur, prev):
    return None if not prev else round(100.0 * (cur - prev) / prev, 1)


@app.get("/api/bi/dashboard")
def bi_dashboard(period: str = "fy", u=Depends(auth)):
    """Management BI: four headline KPIs with decision notes, sales trend, product performance and inventory pressure."""
    need(u, "manager")
    c = db()
    try:
        start, end, pstart, pend = _bi_window(c, period)
        cur = _sales_totals(c, start, end)
        prev = _sales_totals(c, pstart, pend) if pstart else None
        low = c.execute("""SELECT COUNT(DISTINCT v.product_id) products, COUNT(*) positions, SUM(i.stock_qty=0) zero,
            (SELECT COUNT(*) FROM Products) catalogue FROM Inventory i JOIN ProductVariants v ON v.variant_id=i.variant_id
            WHERE i.stock_qty<=i.reorder_level""").fetchone()
        pipeline = c.execute("""SELECT SUM(payment_status='pending' AND status!='cancelled') pending_orders,
            COALESCE(SUM(CASE WHEN payment_status='pending' AND status!='cancelled' THEN total END),0) pending_value,
            SUM(status='cancelled') cancelled_orders, SUM(status IN ('new','packed','shipped')) open_orders
            FROM Orders WHERE created_at>=? AND created_at<?""", (start, end)).fetchone()

        kpis = []
        for key, meta in KPI_DEFINITIONS.items():
            if key == "low_stock_products":
                value, change, context = low["products"], None, (f"{low['products']} of {low['catalogue']} products · "
                                                                 f"{low['positions']} store positions low, {low['zero'] or 0} empty")
            else:
                value = cur[key]
                change = _change(value, prev[key]) if prev else None
                label = "previous 12 months" if period == "fy" else f"previous {period}"
                context = f"vs {label}: {'+' if (change or 0) >= 0 else ''}{change}%" if change is not None else "Whole history"
            kpis.append(dict(key=key, value=value, change_pct=change, context=context, **meta))

        monthly = period in ("all", "12m", "fy")
        bucket = "strftime('%Y-%m',o.created_at)" if monthly else "date(o.created_at,'weekday 0','-6 days')"
        trend = [dict(r) for r in c.execute(f"""SELECT {bucket} bucket, SUM(o.total) revenue, COUNT(*) orders,
            ROUND(1.0*SUM(o.total)/COUNT(*)) aov, COALESCE(SUM(CASE WHEN o.channel='online' THEN o.total END),0) online_revenue
            FROM Orders o WHERE {COMPLETED_SALE} AND o.created_at>=? AND o.created_at<? GROUP BY bucket ORDER BY bucket""", (start, end))]

        products = [dict(r) for r in c.execute(f"""SELECT p.product_id, p.name product, p.category, SUM(oi.quantity) units,
            SUM(oi.quantity*oi.unit_price) revenue, COUNT(DISTINCT o.order_id) orders
            FROM OrderItems oi JOIN Orders o ON o.order_id=oi.order_id JOIN ProductVariants v ON v.variant_id=oi.variant_id
            JOIN Products p ON p.product_id=v.product_id WHERE {COMPLETED_SALE} AND o.created_at>=? AND o.created_at<?
            GROUP BY p.product_id ORDER BY revenue DESC""", (start, end))]
        line_revenue = sum(p["revenue"] for p in products) or 1
        for p in products:
            p["share_pct"] = round(100.0 * p["revenue"] / line_revenue, 1)
        categories = [dict(r) for r in c.execute(f"""SELECT p.category, SUM(oi.quantity) units, SUM(oi.quantity*oi.unit_price) revenue
            FROM OrderItems oi JOIN Orders o ON o.order_id=oi.order_id JOIN ProductVariants v ON v.variant_id=oi.variant_id
            JOIN Products p ON p.product_id=v.product_id WHERE {COMPLETED_SALE} AND o.created_at>=? AND o.created_at<?
            GROUP BY p.category ORDER BY revenue DESC""", (start, end))]
        for x in categories:
            x["share_pct"] = round(100.0 * x["revenue"] / line_revenue, 1)

        inv_products = [dict(r) for r in c.execute("""SELECT p.product_id, p.name product, p.category, SUM(i.stock_qty) on_hand,
            SUM(i.stock_qty<=i.reorder_level) low_positions, SUM(i.stock_qty=0) zero_positions, COUNT(*) positions,
            SUM(CASE WHEN i.stock_qty<=i.reorder_level THEN MAX(i.reorder_level*2-i.stock_qty,i.reorder_level) ELSE 0 END) suggested_units
            FROM Inventory i JOIN ProductVariants v ON v.variant_id=i.variant_id JOIN Products p ON p.product_id=v.product_id
            GROUP BY p.product_id HAVING low_positions>0 ORDER BY zero_positions DESC, low_positions DESC LIMIT 10""")]
        inv_stores = [dict(r) for r in c.execute("""SELECT s.store_id, s.name store, s.city, SUM(i.stock_qty<=i.reorder_level) low_positions,
            SUM(i.stock_qty=0) zero_positions, COUNT(*) positions
            FROM Inventory i JOIN Stores s ON s.store_id=i.store_id GROUP BY s.store_id ORDER BY low_positions DESC, zero_positions DESC""")]
        version = c.execute("""SELECT (SELECT COALESCE(MAX(order_id),0) FROM Orders) || '-' ||
            (SELECT COUNT(*) FROM Orders WHERE status='cancelled' OR payment_status='paid') || '-' ||
            (SELECT COALESCE(MAX(movement_id),0) FROM InventoryMovements)""").fetchone()[0]
        return dict(period=period, start=start, end_exclusive=end, previous_start=pstart, generated_at=now(), data_version=version,
                    kpis=kpis, pipeline=dict(pipeline), trend=trend, trend_granularity="month" if monthly else "week",
                    products=products, categories=categories, inventory_products=inv_products, inventory_stores=inv_stores,
                    notes=["A completed sale is a paid, non-cancelled order. Pending (unpaid) checkouts are shown separately.",
                           "Product and category revenue use line prices before order-level discounts, so they can sum slightly above total revenue.",
                           "The window ends at the most recent order in the database; inventory figures are always current.",
                           "All data are synthetic demo records."])
    finally:
        c.close()


@app.get("/api/audit")
def audit_log(u=Depends(auth)):
    need(u, "manager")
    c = db(); rows = [dict(r) for r in c.execute("SELECT at,user,action,detail FROM AuditLog ORDER BY log_id DESC LIMIT 50")]; c.close()
    return rows


@app.post("/api/backup")
def backup(u=Depends(auth)):
    need(u, "manager")
    default_backup_dir = "/tmp/backups" if (os.environ.get("VERCEL") or not os.access(BASE, os.W_OK)) else os.path.join(BASE, "backups")
    backup_dir = os.environ.get("QR_BACKUP_DIR", default_backup_dir)
    os.makedirs(backup_dir, exist_ok=True)
    dst = os.path.join(backup_dir, f"qazaq_republic_{datetime.now():%Y%m%d_%H%M%S}.db")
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
