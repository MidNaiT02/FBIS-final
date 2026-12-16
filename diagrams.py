import json, sqlite3, textwrap, subprocess, os
import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle, Circle, Polygon, FancyArrowPatch
plt.rcParams["font.family"] = "DejaVu Sans"
os.makedirs("figures", exist_ok=True)
FIG = "figures"
NAVY, BLUE, ORANGE, GREY, RED, GREEN = "#1F3864", "#2F5496", "#E48A2A", "#D9D9D9", "#C0392B", "#2E8B57"

# =============== 1. Value chain ===============
def value_chain():
    fig, ax = plt.subplots(figsize=(9.4, 3.5)); ax.set_xlim(0, 100); ax.set_ylim(0, 40); ax.axis("off")
    sup = [("Firm infrastructure", "Finance, logistics and retail,\nmanaged centrally for 12 stores", False),
           ("HR management", "Store and manager teams need\nrole-based screens and training", False),
           ("Technology development", "One IS for orders, inventory,\nCRM, dashboard and forecast", True),
           ("Procurement", "Supplier directory, lead times\nand purchase-order workflow", True)]
    for i, (t, d, hi) in enumerate(sup):
        y = 39.2 - (i+1)*4.6
        ax.add_patch(Rectangle((1, y), 80, 4.2, fc=ORANGE if hi else GREY, ec="white"))
        ax.text(3, y+3.0, t, fontsize=8.1, weight="bold", va="center", color="white" if hi else "black")
        ax.text(3, y+1.0, d.replace("\n", " "), fontsize=6.6, va="center", color="white" if hi else "#333")
    ax.text(90.5, 29, "Margin", fontsize=9, weight="bold", rotation=270, va="center", color=NAVY)
    prim = [("Inbound\nlogistics", "Supplier lead times\nand purchase orders\ntracked", True),
            ("Operations", "Stock held in 12 stores:\none view by size\nand store", True),
            ("Outbound\nlogistics", "Online orders reserved,\npacked and shipped;\nstatus tracked", True),
            ("Marketing\nand sales", "Online revenue share\n17% in demo data;\n20% project target", True),
            ("Service", "CRM segments, order\nhistory and returns\nwith reasons", True)]
    w = 18.6
    for i, (t, d, hi) in enumerate(prim):
        x = 1 + i*w
        ax.add_patch(Polygon([[x, 0.5], [x+w-2.5, 0.5], [x+w, 8], [x+w-2.5, 15.5], [x, 15.5], [x+2.5, 8]], closed=True, fc=ORANGE if hi else GREY, ec="white", lw=2))
        ax.text(x+w/2+0.5, 11.9, t, ha="center", va="center", fontsize=7.8, weight="bold", color="white" if hi else "black")
        ax.text(x+w/2+0.5, 5.0, d, ha="center", va="center", fontsize=6.3, color="white" if hi else "#333")
    ax.text(1, 18.0, "Primary activities", fontsize=8, weight="bold", color=NAVY)
    ax.text(1, 39.3, "Support activities", fontsize=8, weight="bold", color=NAVY)
    ax.add_patch(Rectangle((58, 17.2), 2.2, 1.6, fc=ORANGE)); ax.text(61, 18.0, "= activity where the IS creates advantage", fontsize=7, va="center")
    fig.savefig(f"{FIG}/fig_valuechain.png", dpi=220, bbox_inches="tight"); plt.close(fig)

# =============== 2. BPMN ===============
def bpmn(fname, lanes, elems, flows, notes, markers, color_marker):
    LW, PITCH, BW, BH, LH = 0.85, 0.925, 0.76, 0.46, 0.66
    nl = len(lanes); H = nl*LH + 0.42; Wd = 10.1
    fig = plt.figure(figsize=(Wd, H)); ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, Wd); ax.set_ylim(0, H); ax.axis("off")
    top = H
    lane_y = {}
    for i, name in enumerate(lanes):
        y0 = top - (i+1)*LH; lane_y[name] = y0 + LH/2
        ax.add_patch(Rectangle((0.02, y0), Wd-0.04, LH, fc="#FBFBFB" if i % 2 == 0 else "#F1F4F9", ec="#7F7F7F", lw=0.8))
        ax.add_patch(Rectangle((0.02, y0), LW-0.1, LH, fc=BLUE, ec="#7F7F7F", lw=0.8))
        ax.text(0.02+(LW-0.1)/2, y0+LH/2, name, rotation=90, ha="center", va="center", fontsize=6.4, color="white", weight="bold", linespacing=0.95)
    cx = lambda c: LW + 0.28 + c*PITCH
    box = {}
    for key, (kind, lane, col, label) in elems.items():
        x, y = cx(col), lane_y[lane]
        if kind == "task":
            ax.add_patch(FancyBboxPatch((x-BW/2, y-BH/2), BW, BH, boxstyle="round,pad=0.0,rounding_size=0.06", fc="white", ec=NAVY, lw=1.1))
            ax.text(x, y, label, ha="center", va="center", fontsize=5.9, linespacing=1.02)
            box[key] = dict(l=(x-BW/2, y), r=(x+BW/2, y), t=(x, y+BH/2), b=(x, y-BH/2))
        elif kind == "gw":
            d = 0.19; ax.add_patch(Polygon([[x-d, y], [x, y+d], [x+d, y], [x, y-d]], closed=True, fc="#FFF4D6", ec=NAVY, lw=1.1))
            ax.text(x, y, "×", ha="center", va="center", fontsize=9, color=NAVY)
            ax.text(x, y-d-0.075, label, ha="center", va="center", fontsize=5.6, color="#333")
            box[key] = dict(l=(x-d, y), r=(x+d, y), t=(x, y+d), b=(x, y-d))
        else:
            r = 0.12; ec = RED if kind == "end_bad" else (GREEN if kind == "end" else "#333")
            ax.add_patch(Circle((x, y), r, fc="white", ec=ec, lw=2.4 if kind.startswith("end") else 1.2))
            if label: ax.text(x, y-r-0.075, label, ha="center", va="center", fontsize=5.6, color=ec)
            box[key] = dict(l=(x-r, y), r=(x+r, y), t=(x, y+r), b=(x, y-r))
    def arrow(p, q, style="-|>", ls="-", color="#222"):
        ax.add_patch(FancyArrowPatch(p, q, arrowstyle=style, mutation_scale=7, lw=0.9, color=color, ls=ls, shrinkA=0, shrinkB=0))
    for a, b, kind, label in flows:
        A, B = box[a], box[b]
        if kind == "h":
            arrow(A["r"], B["l"])
        elif kind == "elbow":
            x1, y1 = A["r"]; x2, y2 = B["l"]; xm = (x1+x2)/2
            ax.plot([x1, xm, xm], [y1, y1, y2], color="#222", lw=0.9); arrow((xm, y2), (x2, y2))
        elif kind == "up":
            arrow(A["t"], B["b"])
        elif kind == "down_dash":
            arrow(A["b"], B["t"], ls=(0, (3, 2)), color="#555")
        if label:
            mx, my = ((A["r"][0]+B["l"][0])/2, A["r"][1]+0.07) if kind in ("h",) else ((A["t"][0]+0.07, (A["t"][1]+B["b"][1])/2) if kind in ("up", "down_dash") else (0, 0))
            if kind in ("h", "up", "down_dash"): ax.text(mx, my, label, fontsize=5.5, color="#333", ha="center" if kind == "h" else "left", va="bottom" if kind == "h" else "center")
    for key, txt in markers.items():
        x, y = box[key]["t"] if elems[key][0] != "task" else (box[key]["r"][0]-0.02, box[key]["t"][1]-0.02)
        ax.add_patch(Circle((x, y), 0.085, fc=color_marker, ec="white", lw=0.8, zorder=5)); ax.text(x, y, txt, ha="center", va="center", fontsize=5.5, color="white", weight="bold", zorder=6)
    for i, n in enumerate(notes):
        ax.text(0.1, 0.30 - i*0.14, n, fontsize=6.1, color="#333", va="center")
    fig.savefig(fname, dpi=200); plt.close(fig)

def bpmn_pool_diagram(path, title, mode):
    """Compact BPMN-style collaboration diagram with separate participant pools.

    Sequence flows stay within a participant pool. Dashed message flows cross
    between Customer, Qazaq Republic and Courier pools.
    """
    fig, ax = plt.subplots(figsize=(12.5, 5.6))
    ax.set_xlim(0, 12.5); ax.set_ylim(0, 6.1); ax.axis("off")
    ax.text(0.25, 5.83, title, fontsize=12, weight="bold", color=NAVY, va="center")
    pools = [
        (4.25, 1.15, "CUSTOMER POOL"),
        (1.90, 2.10, "QAZAQ REPUBLIC POOL"),
        (0.25, 1.15, "COURIER POOL"),
    ]
    for y, h, label in pools:
        ax.add_patch(Rectangle((0.25, y), 12.0, h, fc="#FBFCFE", ec="#667085", lw=1.1))
        ax.add_patch(Rectangle((0.25, y), 0.55, h, fc=BLUE, ec="#667085", lw=1.0))
        ax.text(0.525, y+h/2, label, color="white", rotation=90, ha="center", va="center", fontsize=7.0, weight="bold")
    # Internal lanes belong to one Qazaq Republic participant/pool.
    ax.plot([0.80, 12.25], [2.95, 2.95], color="#98A2B3", lw=0.8)
    ax.text(0.88, 3.85, "Online operator / information system", fontsize=7.0, color="#344054", va="center")
    ax.text(0.88, 2.35, "Store team / manager", fontsize=7.0, color="#344054", va="center")

    def task(x, y, w, label, fc="white"):
        ax.add_patch(FancyBboxPatch((x-w/2, y-0.27), w, 0.54,
            boxstyle="round,pad=0.025,rounding_size=0.08", fc=fc, ec=NAVY, lw=1.0))
        ax.text(x, y, label, ha="center", va="center", fontsize=7.0, color="#1D2939")
        return (x-w/2, x+w/2, y)
    def event(x, y, label=""):
        ax.add_patch(Circle((x,y), 0.13, fc="white", ec=GREEN, lw=1.8))
        if label: ax.text(x, y-0.28, label, ha="center", va="top", fontsize=6.5)
        return (x,y)
    def gateway(x,y,label):
        d=0.20
        ax.add_patch(Polygon([[x,y+d],[x+d,y],[x,y-d],[x-d,y]], closed=True, fc="#FFF4D6", ec=NAVY, lw=1.0))
        ax.text(x,y,"×",ha="center",va="center",fontsize=9,color=NAVY)
        ax.text(x,y-0.31,label,ha="center",va="top",fontsize=6.3)
    def seq(a,b, label=None, bend=None):
        # a and b are (x,y) center points. Solid arrow = sequence flow.
        if bend is None:
            ax.add_patch(FancyArrowPatch(a,b,arrowstyle="-|>",mutation_scale=9,lw=1.0,color="#344054"))
        else:
            ax.plot([a[0],bend[0],bend[0],b[0]],[a[1],a[1],b[1],b[1]],color="#344054",lw=1.0)
            ax.add_patch(FancyArrowPatch((bend[0],b[1]),b,arrowstyle="-|>",mutation_scale=9,lw=1.0,color="#344054"))
        if label: ax.text((a[0]+b[0])/2,(a[1]+b[1])/2+0.12,label,fontsize=6.3,color="#344054")
    def msg(a,b,label=None):
        ax.add_patch(FancyArrowPatch(a,b,arrowstyle="-|>",mutation_scale=9,lw=1.0,ls=(0,(4,3)),color=ORANGE))
        if label: ax.text((a[0]+b[0])/2+0.06,(a[1]+b[1])/2,label,fontsize=6.2,color="#9A5B13")

    # Customer participant sequence.
    event(1.15,4.82,"Start")
    c_submit=task(2.45,4.82,1.55,"Submit online order")
    c_result=task(9.75,4.82,1.75,"Receive order outcome")
    c_end=event(11.55,4.82,"End")
    seq((1.28,4.82),(c_submit[0],4.82))
    seq((c_result[1],4.82),(11.42,4.82))

    # Company internal process sequence.
    op_start=event(1.15,3.72)
    op_register=task(2.35,3.72,1.35,"Register order once" if mode=="tobe" else "Manually re-enter order")
    op_stock=task(4.15,3.72,1.45,"View stock by size" if mode=="tobe" else "Ask store to check stock")
    gateway(5.50,3.72,"Available?")
    op_assign=task(6.75,3.72,1.35,"Assign store" if mode=="tobe" else "Confirm by message")
    op_update=task(9.10,3.72,1.75,"Update status in system" if mode=="tobe" else "Update order status manually")
    op_end=event(11.35,3.72)
    seq(op_start,(op_register[0],3.72)); seq((op_register[1],3.72),(op_stock[0],3.72)); seq((op_stock[1],3.72),(5.30,3.72))
    seq((5.70,3.72),(op_assign[0],3.72),"Yes"); seq((op_update[1],3.72),(11.22,3.72))
    # Availability 'No' returns an outcome to the customer; it is not a sequence flow across pools.
    msg((5.50,3.50),(9.10,4.54),"No: unavailable")

    # Store lane, same Qazaq Republic pool (therefore solid sequence flows).
    no_stock_task=task(4.95,2.36,1.75,"Contact customer / offer alternative")
    store_task=task(7.55,2.36,1.55,"Pick and pack order")
    manager_start=event(8.85,2.36)
    manager_task=task(10.05,2.36,1.65,"Review KPI dashboard" if mode=="tobe" else "Prepare report manually")
    manager_end=event(11.35,2.36)
    seq((5.50,3.50),(4.95,2.63),"No",bend=(5.10,3.05))
    seq((op_assign[1]-0.05,3.45),(7.55,2.63),bend=(7.10,3.08))
    seq((store_task[1],2.36),(op_update[0],3.60),bend=(8.55,2.85))
    seq(manager_start,(manager_task[0],2.36)); seq((manager_task[1],2.36),manager_end)
    # Manager monitoring is a separate flow in a lane of the same organization pool.

    # Courier participant sequence and message hand-offs.
    cour_start=event(7.05,0.82)
    cour_collect=task(8.35,0.82,1.30,"Collect parcel")
    cour_deliver=task(10.15,0.82,1.45,"Deliver and confirm")
    cour_end=event(11.60,0.82)
    seq(cour_start,(cour_collect[0],0.82)); seq((cour_collect[1],0.82),(cour_deliver[0],0.82)); seq((cour_deliver[1],0.82),(11.47,0.82))
    # Dashed messages cross participant boundaries (not sequence flows).
    msg((c_submit[1],4.82),(op_register[0],3.82),"Order details")
    msg((no_stock_task[1],2.36),(c_result[0],4.82),"Unavailable notice")
    msg((store_task[1],2.36),(cour_start[0],0.95),"Ready for collection")
    msg((cour_deliver[1],0.95),(c_result[0],4.54),"Delivery confirmation")

    if mode=="tobe":
        note="Implemented: stock lookup, store assignment, status timestamps and in-app low-stock warnings. Customer messages remain manual; email/SMS and courier API are not implemented."
    else:
        note="AS-IS process shown as a project simulation. External participants are separate pools; cross-pool dashed arrows are message flows."
    ax.text(0.30,0.05,note,fontsize=6.8,color="#475467",va="bottom")
    fig.savefig(path,dpi=210,bbox_inches="tight"); plt.close(fig)

def bpmn_diagrams():
    bpmn_pool_diagram(f"{FIG}/fig_bpmn_asis.png", "BPMN collaboration — current / AS-IS process", "asis")
    bpmn_pool_diagram(f"{FIG}/fig_bpmn_tobe.png", "BPMN collaboration — prototype-supported / TO-BE process", "tobe")

# =============== 3. ERD and architecture (graphviz) ===============
def table_node(name, fields, color=BLUE):
    rows = "".join(f'<TR><TD ALIGN="LEFT" PORT="{f.split()[0]}"><FONT POINT-SIZE="9">{f}</FONT></TD></TR>' for f in fields)
    return f'{name} [shape=plaintext label=<<TABLE BORDER="1" CELLBORDER="0" CELLSPACING="0" CELLPADDING="3"><TR><TD BGCOLOR="{color}"><FONT COLOR="white" POINT-SIZE="10"><B>{name}</B></FONT></TD></TR>{rows}</TABLE>>];'
def erd():
    T = {
         "Customers": ["customer_id (PK)", "name", "phone", "city", "created_at"],
         "CustomerAccounts": ["account_id (PK)", "username (UNIQUE)", "customer_id (FK, UNIQUE)", "password_hash"],
         "Products": ["product_id (PK)", "name", "category", "price"],
         "ProductVariants": ["variant_id (PK)", "product_id (FK)", "size", "colour"],
         "Stores": ["store_id (PK)", "name", "city"],
         "Inventory": ["store_id (PK, FK)", "variant_id (PK, FK)", "stock_qty", "reorder_level"],
         "Orders": ["order_id (PK)", "customer_id (FK)", "store_id (FK)", "status", "payment_status", "total", "discount_amount"],
         "OrderItems": ["order_item_id (PK)", "order_id (FK)", "variant_id (FK)", "quantity", "unit_price"],
         "Payments": ["payment_id (PK)", "order_id (FK, UNIQUE)", "method", "status", "amount", "paid_at"],
         "Returns": ["return_id (PK)", "order_item_id (FK, UNIQUE)", "reason", "returned_at"],
         "Suppliers": ["supplier_id (PK)", "name", "city", "delivery_days"],
         "SupplierProducts": ["supplier_id (PK, FK)", "product_id (PK, FK)", "unit_cost"],
         "PurchaseOrders": ["purchase_order_id (PK)", "supplier_id (FK)", "store_id (FK)", "status", "expected_at"],
         "PurchaseOrderItems": ["purchase_item_id (PK)", "purchase_order_id (FK)", "variant_id (FK)", "quantity", "unit_cost"],
         "Promotions": ["promo_id (PK)", "code (UNIQUE)", "segment", "discount_pct", "active"],
         "AuditLog": ["log_id (PK)", "at", "user", "action", "detail"],
         "InventoryMovements": ["movement_id (PK)", "store_id (FK)", "variant_id (FK)", "movement_type", "quantity_delta", "stock_before", "stock_after", "reference_type", "reference_id", "created_at", "created_by"]
    }
    dot = 'digraph G { rankdir=LR; nodesep=0.30; ranksep=0.55; graph [splines=polyline, overlap=false]; node [fontname="DejaVu Sans"]; edge [fontname="DejaVu Sans", fontsize=7, color="#555555", dir=both, arrowtail=none, arrowhead=none];\n'
    for n, f in T.items():
        dot += table_node(n, f, NAVY if n in ("Orders", "OrderItems", "Inventory", "PurchaseOrders") else BLUE) + "\n"
    rels = [
        ("Customers", "CustomerAccounts", "1", "0..1"),
        ("Customers", "Orders", "1", "0..*"),
        ("Stores", "Orders", "1", "0..*"),
        ("Orders", "OrderItems", "1", "1..*"),
        ("Orders", "Payments", "1", "0..1"),
        ("ProductVariants", "OrderItems", "1", "0..*"),
        ("Products", "ProductVariants", "1", "1..*"),
        ("Stores", "Inventory", "1", "0..*"),
        ("ProductVariants", "Inventory", "1", "0..*"),
        ("OrderItems", "Returns", "1", "0..1"),
        ("Suppliers", "SupplierProducts", "1", "0..*"),
        ("Products", "SupplierProducts", "1", "0..*"),
        ("Suppliers", "PurchaseOrders", "1", "0..*"),
        ("Stores", "PurchaseOrders", "1", "0..*"),
        ("PurchaseOrders", "PurchaseOrderItems", "1", "1..*"),
        ("ProductVariants", "PurchaseOrderItems", "1", "0..*"),
        ("Stores", "InventoryMovements", "1", "0..*"),
        ("ProductVariants", "InventoryMovements", "1", "0..*"),
    ]
    for a,b,ca,cb in rels:
        dot += f'{a} -> {b} [taillabel="{ca}", headlabel="{cb}", labeldistance=1.3, labelangle=25];\n'
    dot += '}\n'
    open(f"{FIG}/erd.dot", "w").write(dot)
    subprocess.run(["dot", "-Tpng", "-Gdpi=180", f"{FIG}/erd.dot", "-o", f"{FIG}/fig_erd.png"], check=True)

def arch():
    dot = 'digraph A { rankdir=LR; nodesep=0.28; ranksep=0.5; compound=true; fontname="DejaVu Sans";\nnode [shape=box, style="rounded,filled", fontname="DejaVu Sans", fontsize=9, fillcolor="#FFFFFF", color="#1F3864", penwidth=1.3];\nedge [fontname="DejaVu Sans", fontsize=8, color="#555555"];\nsubgraph cluster_users { label="Users / roles"; style="rounded"; color="#7F7F7F"; fontsize=10;\n  cu [label="Customer\\nshop / payment / tracking"];\n  op [label="Online operator"];\n  st [label="Store staff\\norders / stock / receipt"];\n  mg [label="Manager\\nCRM / BI / audit"]; }\nsubgraph cluster_app { label="Implemented prototype"; style="rounded,filled"; fillcolor="#F1F4F9"; color="#2F5496"; fontsize=10;\n  app [label="FastAPI web application\\ncustomer catalogue + cart, order lifecycle, test payment, stock, CRM, procurement", fillcolor="#FFF4D6"];\n  db [label="SQLite database\\n16 operational tables + audit log", shape=cylinder, fillcolor="#FFF4D6"];\n  bi [label="BI + AI\\nKPI dashboard + four-week Ridge forecast", fillcolor="#FFF4D6"]; }\nsubgraph cluster_future { label="Future integrations — not implemented"; style="rounded,dashed"; color="#B7791F"; fontsize=10;\n  msg [label="Email / SMS notifications", style="rounded,dashed,filled", fillcolor="#FFF9EB"];\n  pay [label="Live payment provider API", style="rounded,dashed,filled", fillcolor="#FFF9EB"];\n  cour [label="Courier / marketplace APIs", style="rounded,dashed,filled", fillcolor="#FFF9EB"]; }\ncu -> app; op -> app; st -> app [label="fulfilment / stock updates"]; mg -> app [label="manager controls"];\napp -> db [dir=both]; db -> bi [label="shared operational data"];\napp -> msg [style=dashed, label="planned"]; app -> pay [style=dashed, label="planned"]; app -> cour [style=dashed, label="planned"];\n}'
    open(f"{FIG}/arch.dot", "w").write(dot)
    subprocess.run(["dot", "-Tpng", "-Gdpi=200", f"{FIG}/arch.dot", "-o", f"{FIG}/fig_arch.png"], check=True)

# =============== 4. Dashboard ===============
def dashboard():
    R = json.load(open("data/results.json"))["kpi"]; con = sqlite3.connect("data/qazaq_republic.db")
    m = pd.read_sql_query("""SELECT substr(created_at,1,7) AS month, channel, SUM(total) AS rev FROM Orders WHERE status='delivered' GROUP BY month, channel""", con)
    pv = m.pivot(index="month", columns="channel", values="rev").fillna(0); pv = pv.iloc[-12:]
    share = 100*pv["online"]/(pv["online"]+pv["store"])
    fig = plt.figure(figsize=(9.6, 5.8)); gt = fig.add_gridspec(1, 6, left=0.04, right=0.98, top=0.90, bottom=0.76, wspace=0.12); gs = fig.add_gridspec(2, 6, left=0.07, right=0.98, top=0.68, bottom=0.10, hspace=0.62, wspace=1.0)
    tiles = [("Online revenue share", f'{R["online_share"]}%', "target 20%", ORANGE), ("Avg online processing", f'{R["avg_hours"]} h', f'{R["pct_over_24h"]}% over 24 h', RED),
             ("Stock-out rate", f'{R["stockout_rate"]}%', "variants at zero stock", BLUE), ("Returned order-item lines", f'{R["return_rate_all"]}%', f'online {R["return_rate_online"]}%, store {R["return_rate_store"]}%', BLUE),
             ("Repeat customers", f'{R["repeat"]}%', "2+ orders in 12 months", BLUE), ("Revenue, 12 months", f'{R["revenue_12m"]/1e6:.1f}M', f'online {R["online_revenue_12m"]/1e6:.1f}M KZT', NAVY)]
    for i, (t, v, s, c) in enumerate(tiles):
        ax = fig.add_subplot(gt[0, i]); ax.axis("off"); ax.add_patch(Rectangle((0, 0), 1, 1, fc="#F7F7F7", ec=c, lw=2.2, transform=ax.transAxes))
        ax.text(0.5, 0.80, t, ha="center", fontsize=6.8, color="#333", transform=ax.transAxes, weight="bold"); ax.text(0.5, 0.45, v, ha="center", va="center", fontsize=15, color=c, weight="bold", transform=ax.transAxes)
        ax.text(0.5, 0.12, s, ha="center", fontsize=6.4, color="#555", transform=ax.transAxes)
    ax = fig.add_subplot(gs[0, :3]); ax.plot(range(12), share.values, color=ORANGE, marker="o", lw=2); ax.axhline(20, color=RED, ls="--", lw=1); ax.text(0.1, 20.4, "target 20%", color=RED, fontsize=7)
    ax.set_xticks(range(12)); ax.set_xticklabels([x[2:] for x in pv.index], fontsize=7, rotation=45); ax.set_title("Online share of delivered revenue by month (%)", fontsize=9); ax.set_ylim(0, 28); ax.grid(alpha=.25); ax.tick_params(labelsize=7)
    ax = fig.add_subplot(gs[0, 3:]); ax.bar(range(12), pv["store"]/1e6, color=BLUE, label="Store"); ax.bar(range(12), pv["online"]/1e6, bottom=pv["store"]/1e6, color=ORANGE, label="Online")
    ax.set_xticks(range(12)); ax.set_xticklabels([x[2:] for x in pv.index], fontsize=7, rotation=45); ax.set_title("Revenue per channel (M KZT)", fontsize=9); ax.set_ylim(0, 21); ax.legend(fontsize=7, loc="upper center", ncol=2); ax.tick_params(labelsize=7); ax.grid(axis="y", alpha=.25)
    sz = R["stockout_by_size"]; order = ["XS", "S", "M", "L", "XL", "4-5Y", "6-7Y", "8-9Y", "One size"]
    ax = fig.add_subplot(gs[1, :3]); ax.bar(order, [sz[k] for k in order], color=[RED if sz[k] >= 7 else BLUE for k in order]); ax.set_title("Stock-out rate by size (% of store-variant rows)", fontsize=9); ax.tick_params(labelsize=7); ax.grid(axis="y", alpha=.25)
    for l in ax.get_xticklabels(): l.set_rotation(30)
    rr = pd.DataFrame(json.load(open("data/results.json"))["res"]["Q5"])
    ax = fig.add_subplot(gs[1, 3:]); ax.barh(rr.category[::-1], rr.return_rate_pct[::-1], color=BLUE); ax.set_title("Returned order-item lines by category (%)", fontsize=9); ax.tick_params(labelsize=7); ax.grid(axis="x", alpha=.25)
    for i, v in enumerate(rr.return_rate_pct[::-1]): ax.text(v+0.1, i, f"{v}", va="center", fontsize=7)
    fig.suptitle("Qazaq Republic online channel dashboard (simulated data, delivered orders, 01.12.2025 - 30.11.2026)", fontsize=10.5, weight="bold", color=NAVY, y=0.985)
    fig.savefig(f"{FIG}/fig_dashboard.png", dpi=200, bbox_inches="tight"); plt.close(fig)

# =============== 5. SQL results screenshot ===============
def sqlshot():
    res = json.load(open("data/results.json"))["res"]
    titles = {"Q1": "Q1 Top 5 products by revenue (KZT, last 12 months)", "Q2": "Q2 Online order processing time", "Q3": "Q3 Online share of delivered revenue",
              "Q4": "Q4 Stores with most sizes at or below reorder level", "Q5": "Q5 Returned delivered order-item lines by category"}
    lines = []
    for k in ["Q1", "Q2", "Q3", "Q4", "Q5"]:
        lines.append(("title", titles[k])); lines += [("row", l) for l in pd.DataFrame(res[k]).to_string(index=False).split("\n")]; lines.append(("gap", ""))
    h = 0.17*len(lines) + 0.5
    fig = plt.figure(figsize=(7.4, h)); ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, 7.4); ax.set_ylim(0, h); ax.axis("off")
    ax.add_patch(Rectangle((0, h-0.34), 7.4, 0.34, fc="#2B2B2B")); ax.text(0.12, h-0.17, "sqlite3 qazaq_republic.db   |   queries.sql   |   results", color="#DDD", fontsize=7.5, va="center", family="DejaVu Sans Mono")
    ax.add_patch(Rectangle((0, 0), 7.4, h-0.34, fc="#1E1E1E")); y = h-0.55
    for kind, t in lines:
        if kind == "title": ax.text(0.12, y, "-- "+t, color="#6A9955", fontsize=7.4, family="DejaVu Sans Mono", va="center", weight="bold")
        elif kind == "row": ax.text(0.12, y, t, color="#D4D4D4", fontsize=7.2, family="DejaVu Sans Mono", va="center")
        y -= 0.17
    fig.savefig(f"{FIG}/fig_sql.png", dpi=200); plt.close(fig)

# BPMN AS-IS / TO-BE and the supply-chain figure are produced by process_diagrams.py (do not overwrite them here).
value_chain(); erd(); arch(); dashboard(); sqlshot()
print("done")
