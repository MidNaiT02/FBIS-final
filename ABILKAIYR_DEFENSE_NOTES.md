# Abilkaiyr Akzhigitov — Data & ERP Defence Notes

**Role:** Data & ERP Lead
**Presentation:** Slide 1 (0:00–0:40); live ERP proof 4:45–5:30. See DEMO_RUNBOOK.md.  
**Module ownership:** shared SQLite database, schema design, seed data, database integrity, ERP stock/sales records and database documentation.

## 1. What I implemented

I developed and maintain the central database used by all parts of the Qazaq Republic information system. Customer e-commerce, employee order processing, supply chain, CRM, BI and AI use the same database. This means a purchase is not stored in a separate demo: its customer, order lines, payment status, stock change and sales value are linked in the same data model.

My contribution includes:

1. Relational database structure and the ERD.
2. Synthetic data generation for the main business tables.
3. Primary keys, foreign keys, unique constraints and validation rules.
4. Atomic order/inventory updates.
5. Live ERP sales and inventory summary.
6. Inventory movement ledger for traceable stock changes.
7. Database validation script, SQL examples and technical documentation.

## 2. Database facts to remember

The checked-in database contains the following core data:

| Table | Current records | What it stores |
|---|---:|---|
| Customers | 7,500 | Customer profiles |
| Products | 20 | Product catalogue |
| ProductVariants | 140 | Size/colour SKUs |
| Stores | 12 | Store locations |
| Inventory | 1,680 | Stock rows by store and variant |
| Orders | 7,806 | Historical customer/store orders |
| OrderItems | 14,250 | Product lines within orders |
| Returns | 778 | Returned order-item lines |
| Suppliers | 20 | Supplier records |
| SupplierProducts | 40 | Product sourcing links and unit costs |

The values are synthetic and generated with a fixed random seed for reproducibility. These are project demonstration records, not verified Qazaq Republic company data.

The application startup migration adds application tables such as `CustomerAccounts`, `Payments`, `PurchaseOrders`, `PurchaseOrderItems`, `Promotions`, `AuditLog` and `InventoryMovements`.

## 3. How to explain the ERD

Use the ERD at `figures/fig_erd.png`.

- **Customers → Orders is one-to-many (1:N):** one customer can place many orders; each order belongs to one customer.
- **Orders → OrderItems is one-to-many (1:N):** an order can contain several product lines.
- **Products → ProductVariants is one-to-many (1:N):** one product can have different sizes and colours.
- **Stores ↔ ProductVariants is many-to-many (M:N):** a store can stock many variants and a variant can be held in many stores. `Inventory` resolves this relationship and uses `(store_id, variant_id)` as a composite primary key.
- **Suppliers ↔ Products is many-to-many (M:N):** multiple suppliers may source a product and a supplier may offer many products. `SupplierProducts` stores this relationship and unit cost.
- **Orders → Payments is one-to-zero-or-one (1:0..1) in this prototype:** an order can exist before payment, but the payment table prevents duplicate payment rows for the same order.
- **OrderItems → Returns is one-to-zero-or-one (1:0..1):** a return record is linked to one order-item line, and a line has at most one return record in the current model.

### Why separate Products and ProductVariants?

A T-shirt is one product, but it can be sold in several sizes and colours. The product name, category and price belong in `Products`; the size and colour belong in `ProductVariants`. This avoids copying the same product details into every size/colour row. Inventory then tracks each variant separately in each store.

### Why use a composite key for Inventory?

The combination `(store_id, variant_id)` identifies one stock balance. Store 1's size-M black hoodie has a different stock balance from Store 2's same variant. A single `variant_id` is therefore not enough to identify an inventory row.

## 4. How an order updates stock and sales

In `app.py`, the `/api/orders` operation uses a database transaction:

1. `BEGIN IMMEDIATE` obtains a write lock before checking stock, reducing the risk of two orders reserving the same last units.
2. The system validates that the customer, product variants and inventory rows exist.
3. It chooses a store that can fulfil the entire cart.
4. It inserts the `Orders` header and `OrderItems` lines. The order total is saved, including any checkout discount.
5. It decreases `Inventory.stock_qty` for each selected variant.
6. It writes a `sale_reservation` row to `InventoryMovements`, including the stock before and after the change and the order ID.
7. For a staff-entered demo order, payment is marked paid and a `Payments` row is recorded. For an online customer order, checkout remains pending until the customer completes the simulated payment.
8. It writes an audit entry and commits. If an operation fails, the transaction rolls back.

The order and stock changes are therefore committed together rather than separately.

### Why are there two sales totals?

- `GET /api/erp/summary` is the live operational view. `paid_sales_total` includes paid, non-cancelled orders across all dates, including newly paid orders. `pending_checkout_value` shows unpaid checkouts separately.
- `GET /api/kpis` is a historical BI view. Its revenue measures use delivered orders in a fixed reporting period. This prevents a change to live order activity from silently changing the historical KPI definition.

## 5. Inventory movement ledger

`InventoryMovements` makes stock changes traceable. It stores:

- store and product variant;
- movement type;
- signed quantity change;
- stock before and stock after;
- reference to an order, purchase order or manual adjustment;
- timestamp and user.

Movement types:

- `opening_balance`: baseline snapshot created when the ledger is first introduced;
- `sale_reservation`: stock decreases when an order reserves it;
- `order_cancellation`: reserved stock is restored when an eligible order is cancelled;
- `purchase_receipt`: stock increases when a supplier delivery is received;
- `manual_adjustment`: store staff corrects the inventory count.

The ledger is append-only: database triggers reject update/delete attempts. The opening balance is a starting snapshot, not reconstructed historical movement data from before the ledger existed.

The invariant is:

`quantity_delta = stock_after - stock_before`

And for each store/variant:

`current stock = opening balance + sum(all later signed movements)`

## 6. Data integrity and performance

- Primary keys identify each record.
- Foreign keys prevent invalid references between customers, orders, products, variants, stores and suppliers.
- Unique constraints prevent duplicate usernames, supplier names and key relationships.
- `CHECK` constraints and migration triggers prevent negative stock/prices and invalid order-line quantities.
- `BEGIN IMMEDIATE` keeps multi-step order/inventory and procurement/receipt updates atomic.
- Indexes accelerate order history, status/payment filters, order-line joins, product-variant lookups, inventory lookups and stock-movement history.
- SQL values are passed through parameterized queries rather than concatenated into SQL strings.

## 7. What I can show live

1. Open the manager dashboard and identify **Paid sales**, **Pending checkout value**, **Units on hand** and **Low-stock inventory rows**.
2. Record the current paid-sales value and current stock of a chosen SKU.
3. Create a customer order (or staff order) for that variant.
4. Complete the test payment if it is a customer order.
5. Refresh the manager dashboard: paid sales increases after payment; pending checkout value decreases; units on hand decreases after the order reserves stock.
6. Open the inventory movement ledger and point to the `sale_reservation` row with the related order ID.
7. Cancel an eligible order or receive a purchase order; show the positive movement and the updated inventory quantity.
8. Run `python validate_database.py` to show zero foreign-key violations, valid totals and a reconciled stock ledger.

## 8. Commands and files

Run from the `FBIS-main` folder:

```bash
python -m pip install -r requirements.txt
uvicorn app:app --reload
```

In another terminal:

```bash
python validate_database.py
python test_app.py
```

Key files:

- `data.py` — reproducible synthetic database/CSV generator; resolves paths relative to its own file.
- `app.py` — connection settings, migrations, transactions, ERP summary and inventory movement APIs.
- `validate_database.py` — database integrity and reconciliation checks.
- `test_app.py` — integration tests for order-to-stock, payments, purchase receipts, manual adjustments and ledger protection.
- `DATABASE_DESIGN.md` — full data dictionary and relationship documentation.
- `data/queries.sql`, `data/erp_queries.sql` — analytical and ERP SQL examples.
- `figures/erd.dot`, `figures/fig_erd.png` — editable ERD source and rendered diagram.

**Important:** Running `python data.py` regenerates and overwrites the synthetic database and CSV files. Back up any demo data before running it. Then start the app so migrations recreate application-owned tables and demo records.

## 9. Defence speech (about 75–90 seconds)

“My responsibility was the database and ERP foundation of our information system. I designed the shared relational database so that all modules use one source of truth. For example, a customer is connected to their orders, each order is connected to its product variants, and inventory is tracked for every size and colour in every store.

The main relationships include one customer to many orders, one order to many order items, and many-to-many relationships between stores and product variants through the Inventory table, and between suppliers and products through SupplierProducts.

When an order is created, the system validates stock and updates the order, order items and inventory inside one database transaction. It also records the stock change in our InventoryMovements ledger. This gives us a history of sales reservations, cancelled-order stock restoration, supplier receipts and manual adjustments.

I also implemented data-integrity rules, indexes, live ERP totals and a validation script. The database currently contains 7,500 customers, 20 products, 20 suppliers, 7,806 orders and 1,680 inventory records. All sample data is synthetic. The validation confirms SQLite integrity, zero foreign-key violations and reconciliation between the movement ledger and current stock.”

## 10. Likely defence questions

**Q: Why did you choose SQLite?**  
A: It is lightweight, file-based and sufficient for this academic prototype. It supports relational tables, SQL joins, transactions, indexes and foreign-key constraints without requiring a separate database server. A production multi-user deployment could migrate to PostgreSQL.

**Q: What is a primary key?**  
A: A field, or combination of fields, that uniquely identifies a row. For example, `customer_id` uniquely identifies a customer. `Inventory` uses a composite key of `store_id` and `variant_id`.

**Q: What is a foreign key?**  
A: A field that references a key in another table. `Orders.customer_id` references `Customers.customer_id`, preventing an order from pointing to a customer that does not exist.

**Q: Why is Inventory a separate table?**  
A: Stock changes by store and product variant. Putting one quantity in `Products` would not show that a size-M black hoodie may have 10 units in one store and 2 in another.

**Q: How do you prevent overselling?**  
A: The server starts a write transaction with `BEGIN IMMEDIATE`, reads available stock, rejects an insufficient quantity and reserves stock before committing the order. Other writers must wait until that transaction ends.

**Q: What happens if updating stock fails after creating an order?**  
A: The operation is inside one transaction. The exception causes a rollback, so the order header, order lines, stock change and ledger entry do not remain partially committed.

**Q: How do you know stock movements are correct?**  
A: Every application-managed stock change writes a movement row in the same transaction. The validator checks that each movement's change equals after minus before, and that opening stock plus all movements equals current inventory.

**Q: Does a pending customer checkout count as revenue?**  
A: No. It appears in pending checkout value. After the test payment succeeds, it moves into paid sales. The BI revenue KPI separately uses delivered orders for its historical reporting definition.

**Q: What is the difference between a database and ERP?**  
A: The database stores related business records. ERP is the integrated business functionality that uses those records to coordinate orders, products, stock, suppliers and sales.

**Q: Is this actual Qazaq Republic data?**  
A: No. The records and supplier contact details are simulated for the academic prototype. The system demonstrates the intended business process, not actual company performance.
