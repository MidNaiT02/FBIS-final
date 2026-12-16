# Change log — exam-readiness upgrade

## BI & AI upgrade (Abdulaziz)
- Added `GET /api/bi/dashboard` with the four exam KPIs: total revenue, total orders, average order value and low-stock products. Each KPI includes its formula, change vs the previous period and the decision it supports. The response also covers sales trend, category and product performance, and inventory pressure.
- Rebuilt the manager Dashboard: KPI cards, period filter, SVG charts with tooltips and data tables, and a 10-second live refresh that highlights changed KPIs.
- `forecast.py` is now a shared module used by both the API and the CLI. It reads demand from SQLite, excludes incomplete or gap weeks, runs rolling-origin validation for horizons 1–4 against three baselines, and builds an 80% forecast range.
- The AI forecast screen adds an actual-vs-forecast chart, a business recommendation, a per-category purchasing plan from live stock and open POs, validation by horizon, and a plain-language explanation for managers.
- `analysis.py` adds KPI growth, category/product performance, a seasonality index and inventory-pressure analysis, plus `fig_dashboard.png` and `fig_sales_analysis.png`. Added `BI_AI_REPORT.md` and `ABDULAZIZ_DEFENSE_NOTES.md`.
- Integration tests check that KPIs equal independent SQL, update after a payment, and that the forecast has valid ranges and beats the naive baseline.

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

## 2026-12-14 — Qazaq Republic visual experience adaptation

- Reworked the active `static/index.html` experience from a plain admin-style landing screen into an editorial Qazaq Republic retail entry page.
- Added a cohesive ink/paper + amber/teal + restrained shimmer visual system in `static/tokens.css` and `static/globals.css`.
- Added an original abstract garment hero illustration, retail journey chapters, brand speech-note, role access section and academic prototype disclosure.
- Restyled the authenticated customer shop with editorial product placeholder art, category/search filters, size/colour variants and a responsive cart layout; all catalogue and transaction data still come from existing API endpoints.
- Re-themed operational, CRM, BI, AI, supplier, purchasing and audit views through shared components without changing backend business logic.
- Added skip link, explicit access-form labels/required states, tab semantics, live feedback regions, active navigation state, visible keyboard focus, high-contrast and reduced-motion styles.
- Added scroll progress, restrained hero parallax and IntersectionObserver reveals with reduced-motion fallback.
- Added Open Graph/Twitter metadata, `static/og-qazaq-republic.svg`, `/robots.txt` and `/sitemap.xml`.
- Added `.gitignore`, `DESIGN.md`, `FRONTEND_ACCEPTANCE.md` and 11 static frontend acceptance tests in `tests/test_frontend.py`.
- Validation: frontend acceptance tests passed; inline JS syntax passed; existing integration tests passed; SQLite validation passed; CSS syntax parsed without errors; key page/assets/API HTTP checks returned 200. Lighthouse and full browser visual review remain unverified because Chromium navigation is blocked in the build environment.

## 2026-12-16 — Process & Supply Chain completion (Alibek)

- Added `OrderStatusHistory` and `GET /api/orders/{id}/history`; order creation, payment, every status change and cancellation are logged (role-scoped; customers do not see staff usernames; historical orders are rebuilt from timestamps).
- Purchase orders can now contain several lines for one supplier (`items[]`); the single-line form still works. Missing store, inactive supplier and unsupported variants are rejected.
- Added integration tests for history, invalid transitions, cancellation stock restore, multi-line PO receipt and the low-stock → PO → receipt demo story.
- Redrew AS-IS and TO-BE BPMN figures and added `fig_supplychain.png` (`process_diagrams.py`); `diagrams.py` no longer overwrites the BPMN figures.
- Added `PROCESS_AUTOMATION.md` and `ALIBEK_DEFENSE_NOTES.md`.
