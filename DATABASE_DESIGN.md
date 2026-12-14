# Database & ERP Design — Qazaq Republic

Owner: **Akzhigitov Abilkaiyr — Data & ERP Lead**

## 1. Purpose

The database is the shared source of truth for the Qazaq Republic retail information system. E-commerce, staff operations, procurement, CRM, BI and the AI forecast read from the same SQLite database. The application uses parameterized SQL statements and enables SQLite foreign-key enforcement on every connection.

The supplied data is synthetic and is intended for an academic prototype. It must not be described as actual company records.

## 2. Main entities and relationships

| Entity | Primary key | Important foreign keys | Purpose |
|---|---|---|---|
| `Customers` | `customer_id` | — | Customer profile, city, phone and registration date |
| `Products` | `product_id` | — | Product catalogue, category and retail price |
| `ProductVariants` | `variant_id` | `product_id → Products` | Size/colour SKU for each product |
| `Stores` | `store_id` | — | Retail store and city |
| `Inventory` | `(store_id, variant_id)` | `store_id → Stores`; `variant_id → ProductVariants` | Stock on hand and reorder threshold per store/SKU |
| `Orders` | `order_id` | `customer_id → Customers`; `store_id → Stores` | Order header, channel, status, dates, payment status and total |
| `OrderItems` | `order_item_id` | `order_id → Orders`; `variant_id → ProductVariants` | Products, quantities and sale-time unit prices |
| `Payments` | `payment_id` | `order_id → Orders` (unique) | Test payment method, status and amount |
| `Returns` | `return_id` | `order_item_id → OrderItems` (unique) | Return reason and date for an order-item line |
| `Suppliers` | `supplier_id` | — | Supplier name, city, lead time and contact placeholder |
| `SupplierProducts` | `(supplier_id, product_id)` | `supplier_id → Suppliers`; `product_id → Products` | Many-to-many supplier catalogue and unit cost |
| `PurchaseOrders` | `purchase_order_id` | `supplier_id → Suppliers`; `store_id → Stores` | Purchase request, destination store and receipt status |
| `PurchaseOrderItems` | `purchase_item_id` | `purchase_order_id → PurchaseOrders`; `variant_id → ProductVariants` | SKU quantities and purchase unit costs |
| `CustomerAccounts` | `account_id` | `customer_id → Customers` (unique) | Customer login and PBKDF2 password hash |
| `Promotions` | `promo_id` | — | Promotion code, customer segment and discount percentage |
| `AuditLog` | `log_id` | — | User/action/detail audit records |
| `InventoryMovements` | `movement_id` | `store_id → Stores`; `variant_id → ProductVariants` | Append-only-style stock movement history with before/after quantities and a business reference |

### Main cardinalities

- One customer can have many orders; each order belongs to one customer.
- One order contains one or more order-item rows.
- One product has many product variants; each variant belongs to one product.
- Stores and variants form a many-to-many relationship through `Inventory`.
- Suppliers and products form a many-to-many relationship through `SupplierProducts`.
- One supplier can receive many purchase orders; each purchase order has purchase-order lines.
- An order can have at most one payment row in this prototype; an order-item line can have at most one return row.
- Each stock movement references one store and one variant. The generic `reference_type` and `reference_id` identify the order, purchase order, or manual adjustment that caused the movement.

See `figures/fig_erd.png` for the ERD. Source: `figures/erd.dot`.

## 3. Keys and integrity rules

1. Primary keys uniquely identify rows. `Inventory` and `SupplierProducts` use composite primary keys because the natural identity is the pair of related entities.
2. Foreign keys prevent orders from referencing missing customers, variants from referencing missing products, and inventory from referencing missing stores or variants.
3. Unique constraints prevent duplicate customer usernames, duplicate customer accounts per customer, duplicate supplier names, duplicate supplier/product pairs and duplicate payment/return associations.
4. `CHECK` constraints and migration triggers reject negative product prices, negative stock, negative reorder levels, zero/negative order quantities and invalid movement arithmetic.
5. Business operations that both change an order and change inventory use `BEGIN IMMEDIATE` and commit or roll back together. This prevents two simultaneous order requests from both reserving the same stock based on an outdated quantity.
6. `Orders.total` stores the order value at checkout, while `OrderItems.unit_price` preserves the sale-time price if the catalogue price later changes. The discount is stored on the order so historic totals are reproducible.
7. `InventoryMovements` records stock changes in the same database transaction as the corresponding stock update. The signed movement quantity must equal `stock_after - stock_before`.

## 4. Inventory movement types

| Type | Quantity delta | Created when |
|---|---:|---|
| `opening_balance` | Initial stock | App migration records the current inventory snapshot as the ledger starting point |
| `sale_reservation` | Negative | An online order reserves stock |
| `order_cancellation` | Positive | An eligible new/packed order is cancelled and reserved stock is restored |
| `purchase_receipt` | Positive | A supplier purchase order is received |
| `manual_adjustment` | Positive or negative | Authorized store staff corrects the physical count |

The opening snapshot is deliberately timestamped as a baseline, not as reconstructed historical activity. The project does not claim to contain complete stock movement history before this ledger was introduced.

## 5. ERP sales and stock totals

The live endpoint `GET /api/erp/summary` returns operational totals from the shared database:

- `paid_sales_total`: sum of paid, non-cancelled orders, including current-day transactions.
- `pending_checkout_value`: value of unpaid, non-cancelled orders awaiting customer payment.
- `units_on_hand`: total units currently in inventory across all stores and variants.
- `low_stock_rows`: inventory store/SKU rows at or below their reorder threshold.
- `retail_stock_value`: estimated stock value at current retail price; this is not supplier cost or accounting valuation.

The historical BI endpoint `GET /api/kpis` intentionally reports delivered-order metrics for its configured reporting period. The live ERP summary is separate so a newly paid order changes the operational sales total immediately, while the historical BI revenue definition remains consistent.

## 6. Indexes

The application migration creates indexes for customer/date order lookups, status/payment/date filters, order-item joins, product-variant lookups, inventory lookups by variant/store, and recent stock movements. These indexes support the app's common query paths without changing stored business values.

## 7. Data volume and validation

The exam requires at least 20 records in each main table. The generated dataset contains substantially more than this for Customers, Orders and Inventory, and at least 20 Products and Suppliers. The exact counts in the checked-in database can be verified with:

```bash
python validate_database.py
```

The validator runs the idempotent app migration and then checks:

- required row minimums;
- SQLite `integrity_check` and `foreign_key_check`;
- nonnegative product prices and stock;
- positive order quantities and valid line prices;
- order-header totals against order-item lines and locked discounts;
- inventory movement arithmetic;
- reconciliation of opening stock plus signed movements against current inventory.

To regenerate the synthetic historical dataset from the project directory:

```bash
python data.py
uvicorn app:app --reload
python validate_database.py
```

**Warning:** `python data.py` regenerates the synthetic database and CSV files. Back up any working demo data first. Starting the app runs migrations that create application-owned tables and seed the demo accounts, suppliers and promotion.

## 8. Useful SQL checks

```sql
-- Current total stock per product
SELECT p.name, SUM(i.stock_qty) AS units_on_hand
FROM Inventory i
JOIN ProductVariants v ON v.variant_id = i.variant_id
JOIN Products p ON p.product_id = v.product_id
GROUP BY p.product_id, p.name
ORDER BY units_on_hand DESC;

-- Current paid sales total
SELECT COALESCE(SUM(total), 0) AS paid_sales_kzt
FROM Orders
WHERE payment_status = 'paid' AND status <> 'cancelled';

-- Verify inventory ledger balance
SELECT i.store_id, i.variant_id, i.stock_qty,
       COALESCE(SUM(m.quantity_delta), 0) AS ledger_stock
FROM Inventory i
LEFT JOIN InventoryMovements m
  ON m.store_id = i.store_id AND m.variant_id = i.variant_id
GROUP BY i.store_id, i.variant_id
HAVING ledger_stock <> i.stock_qty;
```
