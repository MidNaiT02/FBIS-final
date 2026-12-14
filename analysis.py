import sqlite3, json, numpy as np, pandas as pd
con = sqlite3.connect("data/qazaq_republic.db")
P0, P1 = "2025-12-01", "2026-12-01"   # KPI period: last 12 months to 30.11.2026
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
        f.write(f"-- {k}: {qq}\n{sql}\n\n")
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
