# Change log — exam-readiness upgrade

## Customer-facing commerce and roles
- Added customer registration and customer-account login. Customer passwords are stored as PBKDF2-SHA256 hashes with per-account salts.
- Added a responsive product catalogue, cart, order placement, simulated card/wallet payment and customer-only order tracking.
- Added payment-state control: customer orders remain pending until simulated payment succeeds; staff fulfilment cannot advance an unpaid order.
- Expanded the API role model to customer, operator, store staff and manager while retaining the existing store-level access boundary.

## Supply chain and CRM
- Added 20 synthetic suppliers and supplier-product relationships with indicative delivery lead times.
- Added purchase orders and goods receipt; receiving an order updates the inventory balance in the selected store.
- Expanded low-stock alerts with suggested reorder quantity, supplier and lead-time information.
- Added customer purchase history, New/Regular/VIP segments and an automatic 10% VIP promotion after three delivered orders. The promotion is locked into the order total at checkout.

## BI and AI
- Added an in-app four-week category-level demand forecast using Ridge regression with lag, moving-average and seasonality features.
- Added model validation details from the existing forecast experiment.
- Added decision guidance under the management dashboard KPI cards.

## Data and validation
- Expanded the catalogue to 20 products while preserving the original synthetic order sampling logic.
- Added safe startup migrations for customer accounts, suppliers, supplier-product mappings, purchase orders, purchase-order items, payments and new order fields.
- Replaced the narrow smoke test with API integration tests for all major exam-demo flows.
- Updated README, the team contribution page, business presentation and demo runbook.

## Known limits
- The project still uses synthetic data and staff demo credentials.
- Payments are simulated; suppliers and lead times are sample records; no external provider APIs are connected.
- Backup remains manual. Deployment hardening is still required before production use.

## Abilkaiyr ERP/database completion

- Added `InventoryMovements` stock ledger with opening snapshots and transactional records for sales reservations, order cancellations, supplier receipts and manual stock adjustments.
- Added live ERP summary (`/api/erp/summary`) so paid sales and pending checkout value reflect current-day transactions independently of the historical delivered-revenue BI KPIs.
- Added role-scoped inventory movement history (`/api/inventory/movements`).
- Added database indexes and migration-level triggers for core nonnegative/positive value rules.
- Made `data.py` resolve output paths relative to its own file and added database integrity/foreign-key validation after data generation.
- Added `DATABASE_DESIGN.md`, `validate_database.py`, updated ERD, and regression tests for stock ledger and live sales summaries.
