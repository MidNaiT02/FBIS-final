-- Q1: Main-table data volume for the exam (the app migration seeds app-owned tables).
SELECT 'Customers' AS table_name, COUNT(*) AS records FROM Customers
UNION ALL SELECT 'Products', COUNT(*) FROM Products
UNION ALL SELECT 'Suppliers', COUNT(*) FROM Suppliers
UNION ALL SELECT 'Orders', COUNT(*) FROM Orders
UNION ALL SELECT 'Inventory', COUNT(*) FROM Inventory;

-- Q2: Total stock by product across all stores.
SELECT p.product_id, p.name, SUM(i.stock_qty) AS units_on_hand
FROM Inventory i
JOIN ProductVariants v ON v.variant_id=i.variant_id
JOIN Products p ON p.product_id=v.product_id
GROUP BY p.product_id,p.name
ORDER BY units_on_hand DESC;

-- Q3: Live ERP totals: paid sales and pending checkout value.
SELECT
  COALESCE(SUM(CASE WHEN payment_status='paid' AND status<>'cancelled' THEN total ELSE 0 END),0) AS paid_sales_kzt,
  COALESCE(SUM(CASE WHEN payment_status='pending' AND status<>'cancelled' THEN total ELSE 0 END),0) AS pending_checkout_kzt
FROM Orders;

-- Q4: Inventory rows that need attention.
SELECT s.name AS store,p.name AS product,v.size,v.colour,
       i.stock_qty,i.reorder_level
FROM Inventory i
JOIN Stores s ON s.store_id=i.store_id
JOIN ProductVariants v ON v.variant_id=i.variant_id
JOIN Products p ON p.product_id=v.product_id
WHERE i.stock_qty<=i.reorder_level
ORDER BY i.stock_qty,s.name,p.name;

-- Q5: Current stock reconciliation against the immutable movement ledger.
-- A correct result is zero rows.
SELECT i.store_id,i.variant_id,i.stock_qty,
       COALESCE(SUM(m.quantity_delta),0) AS ledger_stock
FROM Inventory i
LEFT JOIN InventoryMovements m
  ON m.store_id=i.store_id AND m.variant_id=i.variant_id
GROUP BY i.store_id,i.variant_id
HAVING ledger_stock<>i.stock_qty;

-- Q6: Inspect the latest inventory events with product and store labels.
SELECT m.movement_id,m.created_at,m.movement_type,m.quantity_delta,
       m.stock_before,m.stock_after,m.reference_type,m.reference_id,m.created_by,
       s.name AS store,p.name AS product,v.size,v.colour
FROM InventoryMovements m
JOIN Stores s ON s.store_id=m.store_id
JOIN ProductVariants v ON v.variant_id=m.variant_id
JOIN Products p ON p.product_id=v.product_id
ORDER BY m.movement_id DESC
LIMIT 25;
