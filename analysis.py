"""Business analysis for Qazaq Republic (owner: Bakhramov Abdulaziz, BI & AI lead).

Run ``python analysis.py`` from the project root. It reads the shared SQLite database and
produces:

* data/queries.sql + data/results.json  - the eight business SQL questions (Q1-Q8) and the
  KPI block used by the written report and diagrams.py;
* data/bi_analysis.json                 - the four management KPIs, sales trend, category and
  product performance, seasonality and inventory pressure;
* figures/fig_dashboard.png             - static picture of the management dashboard;
* figures/fig_sales_analysis.png        - historical sales analysis (seasonality, growth).

KPI definitions are identical to GET /api/bi/dashboard in app.py: a completed sale is a paid,
non-cancelled order. All data are synthetic.
"""
import json
import os
import sqlite3

import numpy as np
import pandas as pd

BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.environ.get("QR_DB", os.path.join(BASE, "data", "qazaq_republic.db"))
P0, P1 = "2025-12-01", "2026-12-01"   # KPI period: last 12 months to 30.11.2026
PP0 = "2024-12-01"                    # previous 12 months, for growth
COMPLETED = "o.status!='cancelled' AND o.payment_status='paid'"
CAT_ORDER = ["Accessories", "Bottoms", "Hoodie", "Kids", "Outerwear", "T-shirt"]
# Categorical colours validated for colour-vision deficiency (light surface); status colours only for stock state.
CAT_COLOURS = dict(zip(CAT_ORDER, ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17"]))
INK, INK2, GRID, CRITICAL, WARNING = "#191919", "#666666", "#e7e7e7", "#dc3c3d", "#fbb315"


def sql_report():
    """Original eight SQL business questions and KPI block (kept for the report and diagrams.py)."""
    con = sqlite3.connect(DB)
    q = {}
    q["Q1"] = ("Which products earn the most revenue (last 12 months)?", f"""SELECT p.name AS product, p.category, SUM(oi.quantity * oi.unit_price) AS revenue_kzt
    FROM OrderItems oi
    JOIN Orders o ON o.order_id = oi.order_id
    JOIN ProductVariants v ON v.variant_id = oi.variant_id
    JOIN Products p ON p.product_id = v.product_id
    WHERE o.status = 'delivered' AND o.created_at >= '{P0}' AND o.created_at < '{P1}'
    GROUP BY p.name, p.category ORDER BY revenue_kzt DESC LIMIT 5;""")
    q["Q2"] = ("How long does online order processing take (hours from order to dispatch)?", f"""SELECT COUNT(*) AS shipped_orders,
           ROUND(AVG((julianday(shipped_at) - julianday(created_at)) * 24), 2) AS avg_hours,
           ROUND(100.0 * SUM(CASE WHEN (julianday(shipped_at) - julianday(created_at)) * 24 > 24 THEN 1 ELSE 0 END) / COUNT(*), 1) AS pct_over_24h
    FROM Orders
    WHERE channel = 'online' AND shipped_at IS NOT NULL AND created_at >= '{P0}' AND created_at < '{P1}';""")
    q["Q3"] = ("What share of delivered revenue is online (target 20%)?", f"""SELECT ROUND(100.0 * SUM(CASE WHEN channel = 'online' THEN total ELSE 0 END) / NULLIF(SUM(total), 0), 1) AS online_share_pct
    FROM Orders WHERE status = 'delivered' AND created_at >= '{P0}' AND created_at < '{P1}';""")
    q["Q4"] = ("Which sizes are at or below the reorder level, by store (top 5 stores)?", """SELECT s.name AS store, s.city, COUNT(*) AS variants_at_or_below_reorder,
           SUM(CASE WHEN i.stock_qty = 0 THEN 1 ELSE 0 END) AS zero_stock
    FROM Inventory i JOIN Stores s ON s.store_id = i.store_id
    WHERE i.stock_qty <= i.reorder_level
    GROUP BY s.store_id ORDER BY variants_at_or_below_reorder DESC LIMIT 5;""")
    q["Q5"] = ("What percentage of delivered order-item lines were returned by category (last 12 months)?", f"""SELECT p.category, COUNT(DISTINCT oi.order_item_id) AS order_item_lines_delivered,
           COUNT(DISTINCT r.order_item_id) AS returned_order_item_lines,
           ROUND(100.0 * COUNT(DISTINCT r.order_item_id) / NULLIF(COUNT(DISTINCT oi.order_item_id), 0), 1) AS return_rate_pct
    FROM OrderItems oi
    JOIN Orders o ON o.order_id = oi.order_id
    JOIN ProductVariants v ON v.variant_id = oi.variant_id
    JOIN Products p ON p.product_id = v.product_id
    LEFT JOIN Returns r ON r.order_item_id = oi.order_item_id
    WHERE o.status = 'delivered' AND o.created_at >= '{P0}' AND o.created_at < '{P1}'
    GROUP BY p.category ORDER BY return_rate_pct DESC;""")
    q["Q6"] = ("What share of customers bought again (last 12 months)?", f"""SELECT ROUND(100.0 * SUM(CASE WHEN n > 1 THEN 1 ELSE 0 END) / COUNT(*), 1) AS repeat_customer_pct
    FROM (SELECT customer_id, COUNT(*) AS n FROM Orders
          WHERE status = 'delivered' AND created_at >= '{P0}' AND created_at < '{P1}' GROUP BY customer_id);""")
    q["Q7"] = ("What percentage of delivered order-item lines were returned by category and channel (last 12 months)?", f"""SELECT p.category, o.channel, COUNT(DISTINCT oi.order_item_id) AS order_item_lines_delivered,
           COUNT(DISTINCT r.order_item_id) AS returned_order_item_lines,
           ROUND(100.0 * COUNT(DISTINCT r.order_item_id) / NULLIF(COUNT(DISTINCT oi.order_item_id), 0), 1) AS return_rate_pct
    FROM OrderItems oi
    JOIN Orders o ON o.order_id = oi.order_id
    JOIN ProductVariants v ON v.variant_id = oi.variant_id
    JOIN Products p ON p.product_id = v.product_id
    LEFT JOIN Returns r ON r.order_item_id = oi.order_item_id
    WHERE o.status = 'delivered' AND o.created_at >= '{P0}' AND o.created_at < '{P1}'
    GROUP BY p.category, o.channel ORDER BY p.category, o.channel;""")
    q["Q8"] = ("How does the online share of delivered revenue change month by month (last 12 months)?", f"""SELECT strftime('%Y-%m', created_at) AS month,
           ROUND(100.0 * SUM(CASE WHEN channel = 'online' THEN total ELSE 0 END) / NULLIF(SUM(total), 0), 1) AS online_share_pct
    FROM Orders WHERE status = 'delivered' AND created_at >= '{P0}' AND created_at < '{P1}'
    GROUP BY month ORDER BY month;""")
    res = {}
    with open("data/queries.sql", "w") as f:
        for k, (qq, sql) in q.items():
            df = pd.read_sql_query(sql, con); res[k] = df
            f.write(f"-- {k}: {qq}\n{sql.replace(chr(10) + '    ', chr(10))}\n\n")
            print(k, qq); print(df.to_string(index=False)); print()
    # calibration checks
    h1 = pd.read_sql_query("SELECT ROUND(100.0*SUM(CASE WHEN channel='online' THEN total END)/SUM(total),1) s FROM Orders WHERE status='delivered' AND created_at>='2025-01-01' AND created_at<'2025-07-01'", con)
    print("online share H1 2025:", h1.s[0])
    oo = pd.read_sql_query(f"SELECT created_at, status, channel, shipped_at, total FROM Orders WHERE channel='online' AND created_at>='{P0}' AND created_at<'{P1}'", con)
    kp = {}
    kp["online_orders_12m"] = int(len(oo)); kp["online_orders_per_month"] = round(len(oo)/12,1)
    kp["avg_hours"] = float(res["Q2"].avg_hours[0]); kp["pct_over_24h"] = float(res["Q2"].pct_over_24h[0])
    kp["pct_cancelled"] = round(100*(oo.status=="cancelled").mean(),1)
    kp["pct_delayed_or_cancelled"] = round(100*(((pd.to_datetime(oo.shipped_at)-pd.to_datetime(oo.created_at)).dt.total_seconds()/3600>24)|(oo.status=="cancelled")).mean(),1)
    kp["online_share"] = float(res["Q3"].online_share_pct[0]); kp["repeat"] = float(res["Q6"].repeat_customer_pct[0])
    inv = pd.read_sql_query("SELECT * FROM Inventory", con)
    kp["stockout_rate"] = round(100*(inv.stock_qty==0).mean(),1)
    kp["below_reorder"] = round(100*(inv.stock_qty<=inv.reorder_level).mean(),1)
    rr = res["Q5"]
    kp["return_rate_order_item_lines"] = round(100*rr.returned_order_item_lines.sum()/rr.order_item_lines_delivered.sum(),1)
    # Compatibility key retained for the existing dashboard/API consumers.
    kp["return_rate_all"] = kp["return_rate_order_item_lines"]
    ro = pd.read_sql_query(f"""SELECT o.channel,
     COUNT(DISTINCT oi.order_item_id) AS delivered_lines,
     COUNT(DISTINCT r.order_item_id) AS returned_lines
     FROM OrderItems oi JOIN Orders o ON o.order_id=oi.order_id
     LEFT JOIN Returns r ON r.order_item_id=oi.order_item_id
     WHERE o.status='delivered' AND o.created_at>='{P0}' AND o.created_at<'{P1}'
     GROUP BY o.channel""", con)
    kp["return_rate_online"] = round(100*float(ro[ro.channel=='online'].returned_lines.iloc[0])/float(ro[ro.channel=='online'].delivered_lines.iloc[0]),1)
    kp["return_rate_store"] = round(100*float(ro[ro.channel=='store'].returned_lines.iloc[0])/float(ro[ro.channel=='store'].delivered_lines.iloc[0]),1)
    tot = pd.read_sql_query(f"SELECT SUM(total) t, COUNT(*) n, SUM(CASE WHEN channel='online' THEN total END) ot FROM Orders WHERE created_at>='{P0}' AND created_at<'{P1}' AND status='delivered'", con)
    kp["revenue_12m"] = int(tot.t[0]); kp["orders_12m"] = int(tot.n[0]); kp["aov"] = round(tot.t[0]/tot.n[0]); kp["online_revenue_12m"]=int(tot.ot[0])
    ob = pd.read_sql_query(f"SELECT AVG(total) a FROM Orders WHERE channel='online' AND status='delivered' AND created_at>='{P0}' AND created_at<'{P1}'", con); kp["aov_online"]=round(ob.a[0])
    sz = pd.read_sql_query("SELECT v.size, ROUND(100.0*SUM(CASE WHEN i.stock_qty=0 THEN 1 ELSE 0 END)/COUNT(*),1) AS pct FROM Inventory i JOIN ProductVariants v ON v.variant_id=i.variant_id GROUP BY v.size", con)
    kp["stockout_by_size"] = {r["size"]: r["pct"] for _, r in sz.iterrows()}
    print(json.dumps(kp, indent=1))
    json.dump({"kpi":kp, "res":{k:v.to_dict(orient="records") for k,v in res.items()}}, open("data/results.json","w"), indent=1, default=str)
    con.close()


# ------------------------------------------------------------------------------------------
# BI analysis: four management KPIs, trends, product/category performance, inventory pressure
# ------------------------------------------------------------------------------------------
def _q(con, sql, params=()):
    return pd.read_sql_query(sql, con, params=params)


def kpis(con, start, end):
    r = _q(con, f"SELECT COALESCE(SUM(o.total),0) revenue, COUNT(*) orders FROM Orders o "
                f"WHERE {COMPLETED} AND o.created_at>=? AND o.created_at<?", (start, end)).iloc[0]
    rev, n = int(r.revenue), int(r.orders)
    return dict(total_revenue=rev, total_orders=n, average_order_value=round(rev / n) if n else 0)


def bi_analysis(con):
    cur, prev, all_time = kpis(con, P0, P1), kpis(con, PP0, P0), kpis(con, "0000", "9999")
    growth = {k: round(100 * (cur[k] - prev[k]) / prev[k], 1) for k in cur}
    low = _q(con, """SELECT COUNT(DISTINCT v.product_id) products, COUNT(*) positions, SUM(i.stock_qty=0) zero,
        (SELECT COUNT(*) FROM Products) catalogue FROM Inventory i JOIN ProductVariants v ON v.variant_id=i.variant_id
        WHERE i.stock_qty<=i.reorder_level""").iloc[0]
    monthly = _q(con, f"""SELECT strftime('%Y-%m',o.created_at) month, SUM(o.total) revenue, COUNT(*) orders,
        ROUND(1.0*SUM(o.total)/COUNT(*)) aov, SUM(CASE WHEN o.channel='online' THEN o.total ELSE 0 END) online_revenue
        FROM Orders o WHERE {COMPLETED} GROUP BY month ORDER BY month""")
    line = f"""FROM OrderItems oi JOIN Orders o ON o.order_id=oi.order_id JOIN ProductVariants v ON v.variant_id=oi.variant_id
        JOIN Products p ON p.product_id=v.product_id WHERE {COMPLETED}"""
    cat = _q(con, f"""SELECT p.category,
        SUM(CASE WHEN o.created_at>=:p0 AND o.created_at<:p1 THEN oi.quantity*oi.unit_price ELSE 0 END) revenue_12m,
        SUM(CASE WHEN o.created_at>=:pp0 AND o.created_at<:p0 THEN oi.quantity*oi.unit_price ELSE 0 END) revenue_prev_12m,
        SUM(CASE WHEN o.created_at>=:p0 AND o.created_at<:p1 THEN oi.quantity ELSE 0 END) units_12m {line}
        GROUP BY p.category""", dict(p0=P0, p1=P1, pp0=PP0))
    cat["share_pct"] = (100 * cat.revenue_12m / cat.revenue_12m.sum()).round(1)
    cat["growth_pct"] = (100 * (cat.revenue_12m - cat.revenue_prev_12m) / cat.revenue_prev_12m.replace(0, np.nan)).round(1)
    cat["avg_unit_price"] = (cat.revenue_12m / cat.units_12m.replace(0, np.nan)).round(0)
    cat = cat.sort_values("revenue_12m", ascending=False)
    prod = _q(con, f"""SELECT p.name product, p.category,
        SUM(CASE WHEN o.created_at>=:p0 AND o.created_at<:p1 THEN oi.quantity*oi.unit_price ELSE 0 END) revenue_12m,
        SUM(CASE WHEN o.created_at>=:pp0 AND o.created_at<:p0 THEN oi.quantity*oi.unit_price ELSE 0 END) revenue_prev_12m,
        SUM(CASE WHEN o.created_at>=:p0 AND o.created_at<:p1 THEN oi.quantity ELSE 0 END) units_12m {line}
        GROUP BY p.product_id""", dict(p0=P0, p1=P1, pp0=PP0))
    prod["growth_pct"] = (100 * (prod.revenue_12m - prod.revenue_prev_12m) / prod.revenue_prev_12m.replace(0, np.nan)).round(1)
    prod = prod.sort_values("revenue_12m", ascending=False)
    top3_share = round(100 * prod.revenue_12m.head(3).sum() / prod.revenue_12m.sum(), 1)
    season = _q(con, f"""SELECT p.category, CAST(strftime('%m',o.created_at) AS INTEGER) month, SUM(oi.quantity) units {line}
        GROUP BY p.category, month""").pivot(index="month", columns="category", values="units").fillna(0)
    season_idx = (season / season.mean()).round(2)       # 1.0 = average month for that category
    stores = _q(con, """SELECT s.name store, s.city, SUM(i.stock_qty<=i.reorder_level) low_positions, SUM(i.stock_qty=0) zero_positions,
        COUNT(*) positions FROM Inventory i JOIN Stores s ON s.store_id=i.store_id GROUP BY s.store_id ORDER BY low_positions DESC""")
    low_products = _q(con, """SELECT p.name product, p.category, SUM(i.stock_qty<=i.reorder_level) low_positions,
        SUM(i.stock_qty=0) zero_positions, SUM(i.stock_qty) on_hand FROM Inventory i
        JOIN ProductVariants v ON v.variant_id=i.variant_id JOIN Products p ON p.product_id=v.product_id
        GROUP BY p.product_id HAVING low_positions>0 ORDER BY zero_positions DESC, low_positions DESC""")
    peak = {c: int(season[c].idxmax()) for c in season.columns}
    return dict(
        period=f"{P0} to {P1} (exclusive)", previous_period=f"{PP0} to {P0} (exclusive)",
        kpi_12m=dict(cur, low_stock_products=int(low.products), low_stock_positions=int(low.positions),
                     empty_positions=int(low.zero), catalogue_products=int(low.catalogue)),
        kpi_previous_12m=prev, kpi_growth_pct=growth, kpi_all_time=all_time,
        monthly=monthly.to_dict(orient="records"), categories=cat.to_dict(orient="records"),
        products=prod.to_dict(orient="records"), top3_product_revenue_share_pct=top3_share,
        seasonality_index=season_idx.reset_index().to_dict(orient="records"), peak_month_by_category=peak,
        inventory_stores=stores.to_dict(orient="records"), low_stock_products=low_products.to_dict(orient="records")), \
        dict(monthly=monthly, cat=cat, prod=prod, season_idx=season_idx, stores=stores, low_products=low_products)


def _style(ax):
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.spines["bottom"].set_color("#c2c2c2")
    ax.tick_params(colors=INK2, labelsize=7.5, length=0)
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)


def dashboard_figure(res, frames, path="figures/fig_dashboard.png"):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import FancyBboxPatch
    k, g = res["kpi_12m"], res["kpi_growth_pct"]
    fig = plt.figure(figsize=(11, 7.4))
    fig.suptitle("Qazaq Republic management dashboard · last 12 months (01.12.2025–30.11.2026, synthetic data)",
                 fontsize=11, weight="bold", color=INK, x=0.02, ha="left", y=0.985)
    tiles = [("TOTAL REVENUE", f"{k['total_revenue']/1e6:.1f}M ₸", f"{g['total_revenue']:+}% vs previous 12 months",
              "Evaluate financial performance"),
             ("TOTAL ORDERS", f"{k['total_orders']:,}", f"{g['total_orders']:+}% vs previous 12 months", "Evaluate business activity"),
             ("AVERAGE ORDER VALUE", f"{k['average_order_value']:,} ₸", f"{g['average_order_value']:+}% vs previous 12 months",
              "Improve pricing and promotions"),
             ("LOW-STOCK PRODUCTS", f"{k['low_stock_products']} of {k['catalogue_products']}",
              f"{k['low_stock_positions']} store positions low, {k['empty_positions']} empty", "Prioritise replenishment")]
    for i, (t, v, sub, dec) in enumerate(tiles):
        ax = fig.add_axes([0.02 + i * 0.245, 0.80, 0.225, 0.14]); ax.axis("off")
        ax.add_patch(FancyBboxPatch((0, 0), 1, 1, boxstyle="round,pad=0,rounding_size=0.06", fc="#f9f9f9", ec="#e0e0e0",
                                    transform=ax.transAxes))
        ax.text(0.06, 0.80, t, fontsize=7.5, color=INK2, weight="bold", transform=ax.transAxes)
        ax.text(0.06, 0.50, v, fontsize=16, color=INK, weight="bold", transform=ax.transAxes, va="center")
        ax.text(0.06, 0.24, sub, fontsize=7, color=INK2, transform=ax.transAxes)
        ax.text(0.06, 0.07, "Decision: " + dec, fontsize=7, color=INK, transform=ax.transAxes)
    gs = fig.add_gridspec(2, 2, left=0.085, right=0.98, top=0.72, bottom=0.10, hspace=0.55, wspace=0.42)
    m = frames["monthly"].tail(12)
    ax = fig.add_subplot(gs[0, 0]); _style(ax)
    ax.bar(range(len(m)), m.revenue / 1e6, color="#257de0", width=0.7)
    ax.set_xticks(range(len(m))); ax.set_xticklabels([x[2:] for x in m.month], rotation=45)
    ax.set_title("Sales trend · revenue per month (M ₸)", fontsize=9, color=INK, loc="left")
    ax.text(len(m) - 1, m.revenue.iloc[-1] / 1e6 + 0.3, f"{m.revenue.iloc[-1]/1e6:.1f}M", ha="center", fontsize=7, color=INK)
    p = frames["prod"].head(8).iloc[::-1]
    ax = fig.add_subplot(gs[0, 1]); _style(ax); ax.grid(axis="y", visible=False); ax.grid(axis="x", color=GRID, lw=0.8)
    ax.barh(p["product"], p.revenue_12m / 1e6, color=[CAT_COLOURS.get(c, "#999") for c in p.category], height=0.62)
    for i, v in enumerate(p.revenue_12m / 1e6):
        ax.text(v + 0.2, i, f"{v:.1f}M", va="center", fontsize=7, color=INK)
    ax.set_title("Product performance · top 8 by revenue (M ₸)", fontsize=9, color=INK, loc="left")
    cats = [c for c in CAT_ORDER if c in set(p.category)]
    ax.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=CAT_COLOURS[c]) for c in cats], labels=cats, fontsize=6.5,
              loc="lower right", frameon=False)
    c = frames["cat"].iloc[::-1]
    ax = fig.add_subplot(gs[1, 0]); _style(ax); ax.grid(axis="y", visible=False); ax.grid(axis="x", color=GRID, lw=0.8)
    ax.barh(c.category, c.share_pct, color=[CAT_COLOURS.get(x, "#999") for x in c.category], height=0.62)
    for i, (sh, gr) in enumerate(zip(c.share_pct, c.growth_pct)):
        ax.text(sh + 0.6, i, f"{sh}%  ({gr:+}% YoY)" if pd.notna(gr) else f"{sh}%", va="center", fontsize=7, color=INK)
    ax.set_xlim(0, c.share_pct.max() * 1.45)
    ax.set_title("Category share of revenue and growth vs previous year", fontsize=9, color=INK, loc="left")
    s = frames["stores"].iloc[::-1]
    ax = fig.add_subplot(gs[1, 1]); _style(ax); ax.grid(axis="y", visible=False); ax.grid(axis="x", color=GRID, lw=0.8)
    ax.barh(s.store, s.zero_positions, color=CRITICAL, height=0.62, label="Empty (0 units)")
    ax.barh(s.store, s.low_positions - s.zero_positions, left=s.zero_positions, color=WARNING, height=0.62,
            label="Low (at or below minimum)", edgecolor="white", linewidth=1)
    for i, v in enumerate(s.low_positions):
        ax.text(v + 0.4, i, str(v), va="center", fontsize=7, color=INK)
    ax.set_title("Inventory pressure · low store positions by store", fontsize=9, color=INK, loc="left")
    ax.legend(fontsize=6.5, loc="upper center", bbox_to_anchor=(0.5, -0.07), ncol=2, frameon=False)
    fig.text(0.02, 0.012, "Completed sale = paid, non-cancelled order. Product/category revenue uses line prices before order discounts. "
             "Source: shared SQLite database (data/qazaq_republic.db).", fontsize=6.8, color=INK2)
    fig.savefig(path, dpi=200, facecolor="white"); plt.close(fig)


def sales_analysis_figure(res, frames, path="figures/fig_sales_analysis.png"):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    si = frames["season_idx"]
    fig, axs = plt.subplots(1, 2, figsize=(11, 3.8), gridspec_kw=dict(width_ratios=[1.35, 1], wspace=0.3))
    ax = axs[0]; _style(ax)
    months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    for c in [x for x in CAT_ORDER if x in si.columns]:
        ax.plot(si.index, si[c], color=CAT_COLOURS[c], lw=2, marker="o", ms=3.5)
        ax.text(12.25, si[c].iloc[-1], c, color=INK, fontsize=7.5, va="center")
    ax.axhline(1, color="#c2c2c2", lw=1, ls="--")
    ax.set_xticks(range(1, 13)); ax.set_xticklabels(months); ax.set_xlim(0.7, 13.6)
    ax.set_title("Seasonality index by category (1.0 = average month, 2 years of units sold)", fontsize=9, color=INK, loc="left")
    m = frames["monthly"]
    ax = axs[1]; _style(ax)
    ax.plot(range(len(m)), m.aov / 1000, color="#257de0", lw=2, marker="o", ms=3)
    ax.set_xticks(range(0, len(m), 3)); ax.set_xticklabels([x[2:] for x in m.month[::3]], rotation=45)
    ax.set_title("Average order value per month (thousand ₸)", fontsize=9, color=INK, loc="left")
    fig.savefig(path, dpi=200, bbox_inches="tight", facecolor="white"); plt.close(fig)


def main():
    os.chdir(BASE)
    os.makedirs("figures", exist_ok=True)
    sql_report()
    con = sqlite3.connect(DB)
    try:
        res, frames = bi_analysis(con)
    finally:
        con.close()
    k, g = res["kpi_12m"], res["kpi_growth_pct"]
    print("\nFour management KPIs, last 12 months:")
    print(f"  Total revenue        {k['total_revenue']:>14,} KZT  ({g['total_revenue']:+}% vs previous 12 months)")
    print(f"  Total orders         {k['total_orders']:>14,}      ({g['total_orders']:+}%)")
    print(f"  Average order value  {k['average_order_value']:>14,} KZT  ({g['average_order_value']:+}%)")
    print(f"  Low-stock products   {k['low_stock_products']:>14} of {k['catalogue_products']} "
          f"({k['low_stock_positions']} store positions low, {k['empty_positions']} empty)")
    print("\nCategory performance (12 months):")
    print(frames["cat"].to_string(index=False))
    print(f"\nTop-3 products = {res['top3_product_revenue_share_pct']}% of line revenue; peak month by category: {res['peak_month_by_category']}")
    json.dump(res, open("data/bi_analysis.json", "w"), indent=1, default=lambda x: x.item() if hasattr(x, "item") else str(x))
    dashboard_figure(res, frames)
    sales_analysis_figure(res, frames)
    print("Saved data/bi_analysis.json, figures/fig_dashboard.png and figures/fig_sales_analysis.png")


if __name__ == "__main__":
    main()
