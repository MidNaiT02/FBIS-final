import numpy as np, pandas as pd, sqlite3, json
from pathlib import Path

BASE = Path(__file__).resolve().parent
OUT = BASE / "data"
OUT.mkdir(parents=True, exist_ok=True)
rng = np.random.default_rng(2026)

# ---------- Stores (simulated placement of 12 stores in 8 cities) ----------
cities = ["Almaty"]*4 + ["Astana"]*2 + ["Shymkent", "Karaganda", "Aktobe", "Atyrau", "Pavlodar", "Oskemen"]
stores = pd.DataFrame({"store_id": range(1, 13), "name": [f"QR Store {i:02d}" for i in range(1, 13)], "city": cities})
store_w = np.array([1.6, 1.3, 1.1, 1.0, 1.4, 1.0, 0.9, 0.7, 0.6, 0.6, 0.5, 0.5]); store_w /= store_w.sum()

# ---------- Products and variants ----------
prod_spec = [
 ("T-shirt Classic","T-shirt",9900),("T-shirt Oversize","T-shirt",11900),("T-shirt Print A","T-shirt",10900),("T-shirt Print B","T-shirt",10900),
 ("Hoodie Basic","Hoodie",26900),("Hoodie Zip","Hoodie",29900),("Sweatshirt Crew","Hoodie",23900),("Hoodie Heavy","Hoodie",31900),
 ("Trousers Straight","Bottoms",21900),("Joggers","Bottoms",19900),("Shorts","Bottoms",14900),
 ("Kids T-shirt","Kids",8900),("Kids Hoodie","Kids",17900),("Kids Joggers","Kids",13900),
 ("Cap","Accessories",6900),("Tote Bag","Accessories",5900)]
products = pd.DataFrame([(i+1,n,c,p) for i,(n,c,p) in enumerate(prod_spec)], columns=["product_id","name","category","price"])
rows=[]; vid=1
for _, r in products.iterrows():
    sizes = ["S","M","L","XL"] if r.category in ("T-shirt","Hoodie","Bottoms") else (["4-5Y","6-7Y","8-9Y"] if r.category=="Kids" else ["One size"])
    sizes = (["XS"]+sizes) if r.category in ("T-shirt","Hoodie") else sizes
    for sz in sizes:
        for col in ["Black","White"] if r.category!="Accessories" else ["Black","Beige"]:
            rows.append((vid, r.product_id, sz, col)); vid+=1
variants = pd.DataFrame(rows, columns=["variant_id","product_id","size","colour"])
vmap = variants.merge(products, on="product_id")

# ---------- Customers ----------
ncust=7500
custcities = rng.choice(["Almaty","Astana","Shymkent","Karaganda","Aktobe","Atyrau","Pavlodar","Oskemen"], ncust, p=[.34,.24,.12,.07,.06,.05,.06,.06])
customers = pd.DataFrame({"customer_id": range(1,ncust+1), "name":[f"Customer {i:03d}" for i in range(1,ncust+1)],
   "phone":[f"+7 7{rng.integers(0,10)}{rng.integers(0,10)} {rng.integers(100,999)} {rng.integers(10,99)} {rng.integers(10,99)}" for _ in range(ncust)],
   "city":custcities, "created_at":pd.to_datetime("2024-11-15")+pd.to_timedelta(rng.integers(0,740,ncust),unit="D")})

# ---------- Orders (24 months: 2024-12-01 .. 2026-11-30) ----------
start = pd.Timestamp("2024-12-01"); end = pd.Timestamp("2026-11-30")
days = pd.date_range(start, end)
mon_vol = {1:.95,2:.9,3:1.0,4:1.0,5:1.05,6:1.05,7:1.0,8:1.1,9:1.1,10:1.05,11:1.3,12:1.35}
cat_season = {
 "T-shirt":  {1:.6,2:.6,3:.9,4:1.1,5:1.4,6:1.7,7:1.7,8:1.4,9:1.0,10:.7,11:.6,12:.7},
 "Hoodie":   {1:1.5,2:1.4,3:1.0,4:.7,5:.5,6:.4,7:.4,8:.6,9:1.1,10:1.6,11:1.9,12:1.8},
 "Bottoms":  {m:1.0 for m in range(1,13)},
 "Kids":     {1:.8,2:.8,3:.9,4:.9,5:.9,6:.8,7:.9,8:1.6,9:1.5,10:1.0,11:1.0,12:1.4},
 "Accessories":{1:.8,2:.8,3:.8,4:.9,5:1.0,6:1.0,7:1.0,8:.9,9:.9,10:.9,11:1.2,12:1.6}}
cats = list(cat_season)
cat_base = np.array([1.2,1.0,0.6,0.5,0.35])
orders=[]; items=[]; oid=1; oiid=1; used=[]; nxt=0
tot_days=len(days)
for di, d in enumerate(days):
    trend = 1 + 0.25*di/tot_days
    lam = 8.6*mon_vol[d.month]*trend*(1.12 if d.dayofweek>=5 else 1.0)
    n = rng.poisson(lam)
    p_online = 0.075 + 0.075*di/tot_days
    for _ in range(n):
        online = rng.random() < p_online
        sid = rng.choice(stores.store_id, p=store_w)
        t = d + pd.Timedelta(minutes=int(rng.integers(9*60, 22*60)))
        if used and rng.random() < 0.20:
            cust = int(used[int(rng.integers(0, len(used)))])
        else:
            nxt += 1; cust = nxt; used.append(cust)
        k = 1 + rng.poisson(0.8 if not online else 1.2); k=min(k,5)
        w = np.array([cat_base[i]*cat_season[c][d.month] for i,c in enumerate(cats)]); w/=w.sum()
        total=0
        for _ in range(k):
            c = rng.choice(cats, p=w)
            pool = vmap[vmap.category==c]
            row = pool.iloc[int(rng.integers(0,len(pool)))]
            q = 1 if rng.random()<0.9 else 2
            items.append((oiid, oid, int(row.variant_id), q, int(row.price))); oiid+=1
            total += q*int(row.price)
        if online:
            delayed = rng.random() < 0.14
            hrs = rng.uniform(26, 60) if delayed else rng.lognormal(np.log(3.6), 0.55)
            cancelled = rng.random() < (0.10 if delayed else 0.02)
            shipped = None if cancelled else t + pd.Timedelta(hours=float(hrs))
            delivered = None if cancelled else shipped + pd.Timedelta(hours=float(rng.uniform(24, 96)))
            status = "cancelled" if cancelled else "delivered"
            orders.append((oid, cust, "online", int(sid), status, t, shipped, delivered, total))
        else:
            orders.append((oid, cust, "store", int(sid), "delivered", t, t, t, total))
        oid+=1
orders = pd.DataFrame(orders, columns=["order_id","customer_id","channel","store_id","status","created_at","shipped_at","delivered_at","total"])
# Keep customer registration at or before the customer's first synthetic order.
# This preserves realistic referential chronology when the data generator is rerun.
first_order = orders.groupby("customer_id")["created_at"].min()
customers = customers.set_index("customer_id")
customers.loc[first_order.index, "created_at"] = pd.concat(
    [customers.loc[first_order.index, "created_at"], first_order], axis=1
).min(axis=1)
customers = customers.reset_index()
# Historical synthetic rows do not include the packing event timestamp; keep it NULL.
# New prototype orders populate packed_at when staff advances the order status.
orders.insert(6, "packed_at", None)
items = pd.DataFrame(items, columns=["order_item_id","order_id","variant_id","quantity","unit_price"])
# cancelled online orders: no revenue
cancelled_ids = set(orders[orders.status=="cancelled"].order_id)
orders.loc[orders.status=="cancelled","total"] = 0

# ---------- Returns ----------
it = items.merge(orders[["order_id","channel","status","delivered_at"]], on="order_id").merge(vmap[["variant_id","category","size"]], on="variant_id")
it = it[it.status=="delivered"]
prob = np.where(it.channel=="online", 0.12, 0.04) * np.where(it.category.isin(["Hoodie","Bottoms"]), 1.15, 1.0)
ret = it[rng.random(len(it)) < prob]
reason = np.where(ret.channel=="online", rng.choice(["size","defect","changed mind"], len(ret), p=[.55,.12,.33]), rng.choice(["size","defect","changed mind"], len(ret), p=[.45,.15,.40]))
returns = pd.DataFrame({"return_id": range(1,len(ret)+1), "order_item_id": ret.order_item_id.values, "reason": reason,
    "returned_at": (ret.delivered_at + pd.to_timedelta(rng.integers(2,12,len(ret)),unit="D")).values})

# ---------- Additional catalogue records (kept out of historical order sampling) ----------
# The exam asks for at least 20 records in each main table. These four SKUs expand
# the live catalogue without changing the reproducible historical order sample.
extra_specs = [
    (17, "Light Jacket", "Outerwear", 34900),
    (18, "Crew Socks", "Accessories", 3900),
    (19, "Everyday Backpack", "Accessories", 18900),
    (20, "Canvas Belt", "Accessories", 7900),
]
extra_products = pd.DataFrame(extra_specs, columns=["product_id", "name", "category", "price"])
products = pd.concat([products, extra_products], ignore_index=True)
extra_rows = []
vid = int(variants.variant_id.max()) + 1
for pid, _, category, _ in extra_specs:
    sizes = ["S", "M", "L", "XL"] if category == "Outerwear" else ["One size"]
    colours = ["Black", "White"] if category == "Outerwear" else ["Black", "Beige"]
    for sz in sizes:
        for col in colours:
            extra_rows.append((vid, pid, sz, col)); vid += 1
variants = pd.concat([variants, pd.DataFrame(extra_rows, columns=["variant_id", "product_id", "size", "colour"])], ignore_index=True)

# ---------- Inventory (stock on 30.11.2026) ----------
inv=[]
for s in stores.store_id:
    for v in variants.variant_id:
        q = int(rng.poisson(5.2)); 
        if rng.random()<0.05: q=0
        inv.append((s,int(v),q,3))
inventory = pd.DataFrame(inv, columns=["store_id","variant_id","stock_qty","reorder_level"])

# ---------- Save ----------
for name, df in [("customers",customers),("products",products),("product_variants",variants),("stores",stores),
                 ("inventory",inventory),("orders",orders),("order_items",items),("returns",returns)]:
    df.to_csv(OUT / f"{name}.csv", index=False)
db_path = OUT / "qazaq_republic.db"
if db_path.exists(): db_path.unlink()
con = sqlite3.connect(db_path)
con.execute("PRAGMA foreign_keys=ON")
schema = """
CREATE TABLE Customers(customer_id INTEGER PRIMARY KEY, name TEXT NOT NULL, phone TEXT NOT NULL UNIQUE, city TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE Products(product_id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE, category TEXT NOT NULL, price INTEGER NOT NULL CHECK(price>=0));
CREATE TABLE ProductVariants(variant_id INTEGER PRIMARY KEY, product_id INTEGER NOT NULL REFERENCES Products(product_id), size TEXT NOT NULL, colour TEXT NOT NULL, UNIQUE(product_id,size,colour));
CREATE TABLE Stores(store_id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE, city TEXT NOT NULL);
CREATE TABLE Inventory(store_id INTEGER NOT NULL REFERENCES Stores(store_id), variant_id INTEGER NOT NULL REFERENCES ProductVariants(variant_id), stock_qty INTEGER NOT NULL CHECK(stock_qty>=0), reorder_level INTEGER NOT NULL CHECK(reorder_level>=0), PRIMARY KEY(store_id,variant_id));
CREATE TABLE Orders(order_id INTEGER PRIMARY KEY, customer_id INTEGER NOT NULL REFERENCES Customers(customer_id), channel TEXT NOT NULL CHECK(channel IN ('online','store')), store_id INTEGER NOT NULL REFERENCES Stores(store_id), status TEXT NOT NULL CHECK(status IN ('new','packed','shipped','delivered','cancelled')), created_at TEXT NOT NULL, packed_at TEXT, shipped_at TEXT, delivered_at TEXT, total INTEGER NOT NULL CHECK(total>=0));
CREATE TABLE OrderItems(order_item_id INTEGER PRIMARY KEY, order_id INTEGER NOT NULL REFERENCES Orders(order_id), variant_id INTEGER NOT NULL REFERENCES ProductVariants(variant_id), quantity INTEGER NOT NULL CHECK(quantity>0), unit_price INTEGER NOT NULL CHECK(unit_price>=0));
CREATE TABLE Returns(return_id INTEGER PRIMARY KEY, order_item_id INTEGER NOT NULL UNIQUE REFERENCES OrderItems(order_item_id), reason TEXT NOT NULL, returned_at TEXT NOT NULL);
CREATE TABLE AuditLog(log_id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT, user TEXT, action TEXT, detail TEXT);
CREATE TABLE Suppliers(supplier_id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE, city TEXT NOT NULL, delivery_days INTEGER NOT NULL, contact TEXT, active INTEGER NOT NULL DEFAULT 1);
CREATE TABLE SupplierProducts(supplier_id INTEGER REFERENCES Suppliers, product_id INTEGER REFERENCES Products, unit_cost INTEGER NOT NULL, PRIMARY KEY(supplier_id,product_id));
"""
con.executescript(schema)
def put(tbl, df):
    d = df.copy()
    for c in d.columns:
        if str(d[c].dtype).startswith("datetime"): d[c] = d[c].dt.strftime("%Y-%m-%d %H:%M:%S")
    d = d.astype(object).where(d.notna(), None)
    con.executemany(f"INSERT INTO {tbl} VALUES ({','.join('?'*len(d.columns))})", d.values.tolist())
put("Customers",customers); put("Products",products); put("ProductVariants",variants); put("Stores",stores)
put("Inventory",inventory); put("Orders",orders); put("OrderItems",items); put("Returns",returns)

# ---------- Suppliers and product sourcing ----------
supplier_names = [
    "Alatau Textile", "Nomad Garments", "Steppe Cotton", "Silk Road Apparel", "Aspan Fabrics",
    "Orda Manufacturing", "Khan Textile Group", "QazStyle Supply", "Central Asia Knits", "Astana Materials",
    "Arman Accessories", "Turan Stitching", "Zhetysu Textiles", "Caspian Apparel", "Altai Threads",
    "Barys Production", "Korkem Fabrics", "Dala Garment Partners", "Saryarka Supply", "Eurasia Fashion Materials",
]
supplier_cities = ["Almaty", "Astana", "Shymkent", "Karaganda", "Aktobe", "Atyrau", "Pavlodar", "Oskemen"]
con.executemany("INSERT INTO Suppliers(supplier_id,name,city,delivery_days,contact) VALUES(?,?,?,?,?)",
    [(i, name, supplier_cities[(i-1)%len(supplier_cities)], 2+(i*3)%12, f"supplier{i:02d}@example.test")
     for i, name in enumerate(supplier_names, 1)])
for pid, price in con.execute("SELECT product_id,price FROM Products ORDER BY product_id"):
    s1 = ((pid-1) % 20) + 1
    s2 = (s1 % 20) + 1
    base_cost = max(500, int(price * 0.48))
    con.execute("INSERT INTO SupplierProducts(supplier_id,product_id,unit_cost) VALUES(?,?,?)", (s1,pid,base_cost))
    con.execute("INSERT INTO SupplierProducts(supplier_id,product_id,unit_cost) VALUES(?,?,?)", (s2,pid,int(base_cost*1.06)))
con.commit()
foreign_key_errors = con.execute("PRAGMA foreign_key_check").fetchall()
integrity = con.execute("PRAGMA integrity_check").fetchone()[0]
if foreign_key_errors or integrity != "ok":
    con.close()
    raise RuntimeError(f"Generated database failed validation: foreign_keys={foreign_key_errors[:5]}, integrity={integrity}")

counts = {t: int(con.execute(f"select count(*) from {t}").fetchone()[0]) for t in ["Customers","Products","ProductVariants","Stores","Inventory","Orders","OrderItems","Returns","Suppliers","SupplierProducts"]}
counts["total_records"] = sum(counts.values())
counts["online_orders"] = int((orders.channel=="online").sum())
with (OUT / "counts.json").open("w", encoding="utf-8") as f:
    json.dump(counts, f, indent=1)
con.close()
print(counts)
