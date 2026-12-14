-- Q1: Which products earn the most revenue (last 12 months)?
SELECT p.name AS product, p.category, SUM(oi.quantity * oi.unit_price) AS revenue_kzt
FROM OrderItems oi
JOIN Orders o ON o.order_id = oi.order_id
JOIN ProductVariants v ON v.variant_id = oi.variant_id
JOIN Products p ON p.product_id = v.product_id
WHERE o.status = 'delivered' AND o.created_at >= '2025-12-01' AND o.created_at < '2026-12-01'
GROUP BY p.name, p.category ORDER BY revenue_kzt DESC LIMIT 5;

-- Q2: How long does online order processing take (hours from order to dispatch)?
SELECT COUNT(*) AS shipped_orders,
       ROUND(AVG((julianday(shipped_at) - julianday(created_at)) * 24), 2) AS avg_hours,
       ROUND(100.0 * SUM(CASE WHEN (julianday(shipped_at) - julianday(created_at)) * 24 > 24 THEN 1 ELSE 0 END) / COUNT(*), 1) AS pct_over_24h
FROM Orders
WHERE channel = 'online' AND shipped_at IS NOT NULL AND created_at >= '2025-12-01' AND created_at < '2026-12-01';

-- Q3: What share of delivered revenue is online (target 20%)?
SELECT ROUND(100.0 * SUM(CASE WHEN channel = 'online' THEN total ELSE 0 END) / NULLIF(SUM(total), 0), 1) AS online_share_pct
FROM Orders WHERE status = 'delivered' AND created_at >= '2025-12-01' AND created_at < '2026-12-01';

-- Q4: Which sizes are at or below the reorder level, by store (top 5 stores)?
SELECT s.name AS store, s.city, COUNT(*) AS variants_at_or_below_reorder,
       SUM(CASE WHEN i.stock_qty = 0 THEN 1 ELSE 0 END) AS zero_stock
FROM Inventory i JOIN Stores s ON s.store_id = i.store_id
WHERE i.stock_qty <= i.reorder_level
GROUP BY s.store_id ORDER BY variants_at_or_below_reorder DESC LIMIT 5;

-- Q5: What percentage of delivered order-item lines were returned by category (last 12 months)?
SELECT p.category, COUNT(DISTINCT oi.order_item_id) AS order_item_lines_delivered,
       COUNT(DISTINCT r.order_item_id) AS returned_order_item_lines,
       ROUND(100.0 * COUNT(DISTINCT r.order_item_id) / NULLIF(COUNT(DISTINCT oi.order_item_id), 0), 1) AS return_rate_pct
FROM OrderItems oi
JOIN Orders o ON o.order_id = oi.order_id
JOIN ProductVariants v ON v.variant_id = oi.variant_id
JOIN Products p ON p.product_id = v.product_id
LEFT JOIN Returns r ON r.order_item_id = oi.order_item_id
WHERE o.status = 'delivered' AND o.created_at >= '2025-12-01' AND o.created_at < '2026-12-01'
GROUP BY p.category ORDER BY return_rate_pct DESC;

-- Q6: What share of customers bought again (last 12 months)?
SELECT ROUND(100.0 * SUM(CASE WHEN n > 1 THEN 1 ELSE 0 END) / COUNT(*), 1) AS repeat_customer_pct
FROM (SELECT customer_id, COUNT(*) AS n FROM Orders
      WHERE status = 'delivered' AND created_at >= '2025-12-01' AND created_at < '2026-12-01' GROUP BY customer_id);

-- Q7: What percentage of delivered order-item lines were returned by category and channel (last 12 months)?
SELECT p.category, o.channel, COUNT(DISTINCT oi.order_item_id) AS order_item_lines_delivered,
       COUNT(DISTINCT r.order_item_id) AS returned_order_item_lines,
       ROUND(100.0 * COUNT(DISTINCT r.order_item_id) / NULLIF(COUNT(DISTINCT oi.order_item_id), 0), 1) AS return_rate_pct
FROM OrderItems oi
JOIN Orders o ON o.order_id = oi.order_id
JOIN ProductVariants v ON v.variant_id = oi.variant_id
JOIN Products p ON p.product_id = v.product_id
LEFT JOIN Returns r ON r.order_item_id = oi.order_item_id
WHERE o.status = 'delivered' AND o.created_at >= '2025-12-01' AND o.created_at < '2026-12-01'
GROUP BY p.category, o.channel ORDER BY p.category, o.channel;

-- Q8: How does the online share of delivered revenue change month by month (last 12 months)?
SELECT strftime('%Y-%m', created_at) AS month,
       ROUND(100.0 * SUM(CASE WHEN channel = 'online' THEN total ELSE 0 END) / NULLIF(SUM(total), 0), 1) AS online_share_pct
FROM Orders WHERE status = 'delivered' AND created_at >= '2025-12-01' AND created_at < '2026-12-01'
GROUP BY month ORDER BY month;

