# Qazaq Republic — Business Information System

A FastAPI + SQLite information system prototype for a Kazakhstan-based clothing retailer. The application combines ERP, order fulfilment, supply chain, CRM, e-commerce, BI and an AI-assisted demand forecast in one shared database.

> **Data and deployment notice:** operational history, customer records, suppliers, costs and demo accounts in this project are synthetic. They are not verified Qazaq Republic business records. Test payments do not charge real money. This is an academic prototype, not a production-ready commerce platform.

## 1. Run the project

Use Python 3.10 or newer.

```bash
python -m pip install -r requirements.txt
uvicorn app:app --reload
```

Open `http://127.0.0.1:8000`.

### Demo accounts

| Role | Username | Password | What it demonstrates |
|---|---|---|---|
| Manager | `manager` | `manager123` | Dashboard, CRM, suppliers, purchase orders, AI forecast, audit log |
| Operator | `operator` | `operator123` | Staff order entry, stock and low-stock view |
| Store staff | `store01` | `store01` | Store-specific orders, inventory updates and goods receipt |
| Customer | `customer` | `customer123` | Shopping, cart, test payment and personal order tracking |

A customer can also create an account from the sign-in page. Do not reuse these demo credentials in production.

## 2. What is implemented

| Exam requirement | Working implementation |
|---|---|
| Shared ERP database | SQLite tables for customers, products, variants, stores, suppliers, inventory, orders, order items, payments, returns, purchase orders, promotions, customer accounts, audit log and inventory movements. Products and suppliers each have at least 20 records after startup migration. |
| Order process | Online order creation, payment state, store assignment, stock reservation, and `new → packed → shipped → delivered` status flow. Cancellation of eligible orders restores reserved stock. Every lifecycle event is stored in `OrderStatusHistory` (`GET /api/orders/{id}/history`). |
| Supply chain | Low-stock alerts, suggested reorder quantity, supplier delivery lead times, purchase orders (one or several lines per supplier) and goods receipt that increases store inventory. |
| CRM | Customer profiles, complete purchase history, lifetime delivered spending, last purchase and 365-day delivery frequency, segment counts, valuable and repeat filters, and automatic LOYAL10 promotion (New 0, Regular 1–2, VIP 3+ deliveries). |
| E-commerce | Responsive customer catalogue, cart, customer registration, simulated card/wallet payment and personal order tracking. |
| Users and roles | Customer, operator, store staff and manager roles. Each role has a distinct set of screens and API permissions. |
| BI | Live management dashboard (`GET /api/bi/dashboard`) with four KPIs: total revenue, total orders, average order value and low-stock products. Each card shows its formula, change vs the previous period and the decision it supports. Includes a period filter, sales-trend, category, product-performance and inventory-pressure charts, and a 10-second live refresh. Operational KPIs (online share, fulfilment time, returns, repeat rate) remain below. |
| AI | Four-week, category-level demand forecast (`forecast.py`, `GET /api/ai/forecast`). It uses Ridge regression with lag, moving-average, same-week-last-year and seasonal features, trained on live SQLite order history, with an 80% range. It gives a per-category purchasing recommendation from live stock, minimum stock and open POs, and validates on an 8-week hold-out for horizons 1–4 against naive, moving-average and seasonal baselines. |
| Audit and backup | Recent business-action audit log and manager-triggered SQLite backup. |
| ERP sales and stock ledger | Live paid-sales/pending-checkout totals plus a stock movement ledger that records before/after quantities for every app-managed stock change. |


## 2A. Qazaq Republic visual experience

The active application frontend is `static/index.html`, served by the existing FastAPI app. It has been adapted into an editorial retail experience with a hand-made ink/paper layer and restrained cinematic amber/shimmer lighting. The customer landing page introduces the collection and role-based access; after authentication, the original customer, store and manager workflows remain connected to the same `/api/*` endpoints.

Frontend styling is split into `static/tokens.css` (single source of truth for palette, typography, spacing and motion) and `static/globals.css` (responsive layout and reusable visual components). `static/og-qazaq-republic.svg` is the custom social preview image. Dynamic `/robots.txt` and `/sitemap.xml` routes are also provided. Product artwork is a decorative CSS placeholder because no real product photography was supplied; product names, categories, variants and prices come from the database API.

See [DESIGN.md](DESIGN.md) for the design-system mapping and [FRONTEND_ACCEPTANCE.md](FRONTEND_ACCEPTANCE.md) for the six adapted stages, measured text contrast and the remaining browser/Lighthouse checks.

## 3. Main user journey for the defence

1. Sign in as a customer or register a new customer account.
2. Browse products, add a size/colour variant to the cart and place an order.
3. Open **My orders** and complete the simulated card or wallet payment.
4. Sign in as the assigned store employee and move the order through packing, shipping and delivery.
5. Show the inventory reduction and the low-stock alert with a suggested supplier and reorder quantity.
6. As a manager, create a purchase order and receive it; the store's stock increases.
7. Show the manager dashboard, customer segments/automatic VIP promotion and AI forecast.

See [DEMO_RUNBOOK.md](DEMO_RUNBOOK.md) for a timed 10-minute rehearsal plan.

## 4. Run tests and rebuild analytical outputs

From the project root:

```bash
python -m py_compile app.py data.py analysis.py business_case.py forecast.py diagrams.py
python -m unittest tests.test_frontend tests.test_crm tests.test_presentation -v
python build_presentation.py --check
python test_app.py
python validate_database.py
python analysis.py
python business_case.py
python forecast.py
```

`analysis.py` writes the SQL report, `data/bi_analysis.json`, `figures/fig_dashboard.png` and `figures/fig_sales_analysis.png`. `forecast.py` writes the forecast validation (`data/forecast*.json`, `data/forecast_test_results.csv`), `data/forecast_next4.csv` and `figures/fig_forecast.png`. The web app uses the same `forecast.py` code, so the in-app metrics describe the model that produced the forecast. See [BI_AI_REPORT.md](BI_AI_REPORT.md) for KPI definitions, the forecast, validation and the business interpretation.

`test_app.py` runs integration checks against a temporary database copy. It covers role permissions, multi-item order aggregation, deferred payment/refund states, CRM segment totals, supplier choice, purchase-order receipt, inventory movement ledger, live ERP sales totals, BI dashboard KPIs (checked against SQL and after a payment), SQLite-backed AI output and validation, KPIs, audit and backup. The frontend acceptance suite checks responsive layout, accessibility hooks and key UI flows. `validate_database.py` checks table row minimums, SQLite integrity, foreign keys, order totals and stock-ledger reconciliation.

For the database model, entity definitions, keys, relationships, indexes and ERP integrity rules, see [DATABASE_DESIGN.md](DATABASE_DESIGN.md). The live endpoints are `GET /api/erp/summary` and `GET /api/inventory/movements`. `data/erp_queries.sql` contains reusable SQL for row counts, stock totals, sales totals and ledger checks. Abilkaiyr's presentation notes are in `ABILKAIYR_DEFENSE_NOTES.md`.

`diagrams.py` requires the Graphviz system executable (`dot`) as well as the packages in `requirements.txt`.

To rebuild the generated historical data from scratch, run `python data.py` from the project root. **This overwrites the current database and CSV dataset.** Start the app afterwards so startup migrations create demo accounts and add any application-only tables/columns; the generated dataset already includes the supplier catalogue, and migrations safely ensure it is present. The generator keeps the 16-SKU historical sampling stable and adds four catalogue SKUs separately, so the demo catalogue has 20 products without changing the sampled historic sales mix.

## 5. Important scope limits

- All historical operational and customer data are simulated. KPI values are suitable for demonstrating calculations, not for claims about actual company performance.
- The payment flow is a test-mode status change only; no payment provider is connected and no money is charged.
- Supplier contact details are placeholder email addresses. Supplier lead times are assumptions in the demo dataset.
- The AI forecast is an estimate from historical synthetic weekly demand. It is not a guaranteed sales target and does not automatically create purchase orders.
- Low-stock warnings are in-app; push, SMS and email notifications are not connected.
- Backups are manager-triggered/manual. A daily schedule requires an external scheduler and is not configured.
- Courier, payment-provider, messaging and external marketplace integrations are not implemented.
- Passwords for customer accounts use PBKDF2 hashing, but staff demo accounts remain hard-coded for classroom use. Staff demo credentials are stored in the application configuration and the in-memory session store resets on process restart. Before production use, move staff credentials to a hashed account store, persist/revoke sessions safely, add CSRF protection, HTTPS, distributed rate limiting, secret management and deployment monitoring.

## 6. Submission files

- `EXAM_PRESENTATION.pptx` — the only five-slide exam deck, with one slide per student: Data & ERP, Process & Supply Chain, E-commerce & User Roles, BI & AI, CRM & Business Analysis.
- `TEAM_CONTRIBUTIONS.md` — one-page contribution allocation for five members.
- `DEMO_RUNBOOK.md` — 10-minute demo route.
- `BUSINESS_CASE_SUMMARY.md` — illustrative financial case and assumptions.
- `DATABASE_DESIGN.md` — database data dictionary, ERD relationships, constraints, transactions and SQL examples.
- `ABILKAIYR_DEFENSE_NOTES.md` — Data & ERP ownership, demonstration steps, defence speech and likely questions.
- `DESIGN.md` — Qazaq Republic design-system and component mapping.
- `FRONTEND_ACCEPTANCE.md` — adapted six-stage checklist, contrast measurements and audit limitations.
- `tests/test_frontend.py` — static frontend acceptance checks.
- `validate_database.py` — command-line data and integrity validator.
- `ALIBEK_DEFENSE_NOTES.md` — Process & Supply Chain ownership, demo steps, speech and likely questions.
- `BI_AI_REPORT.md` — four KPIs and their decisions, sales/product/inventory analysis, forecast data, model, validation and how AI supports management decisions.
- `ABDULAZIZ_DEFENSE_NOTES.md` — BI & AI ownership, demo steps, speech and likely questions.
- `PROCESS_AUTOMATION.md` — AS-IS vs TO-BE explanation of how automation reduces delays.
- `process_diagrams.py` — draws the AS-IS, TO-BE and supply-chain figures.
- `figures/` — architecture, updated ERD, BPMN, dashboard, SQL and forecast figures.

The project contribution split documents five team members and their feature ownership. The team agreed to use exactly five slides (one per presenter), without an additional title or appendix slide. The three business topics are retained in the relevant slides, speaker notes and detailed business documentation.

## 7. Student 5 CRM and exam materials

- For an isolated exam session use `python run_demo.py`. This does not mutate the supplied database. The existing demo accounts remain unchanged and are for classroom use only.
- Manager and operator can search and page through CRM profiles. Lifetime delivered value is based on order totals after discounts, while the recent frequency covers the last 365 calendar days. Repeat = 2+ delivered orders; valuable = top 10% of positive-spend profiles including ties. Store accounts cannot access full CRM.
- The authenticated customer's account determines eligibility, never delivery-recipient fields. Staff orders require matching name/phone for existing profiles. The backend validates an optional promo_code at preview and creation, applies a single offer and uses the existing Payments and Orders tables. No new database or payment system is introduced.
- `build_presentation.py` builds the single `EXAM_PRESENTATION.pptx` (five students, five slides) using the original theme resource `presentation_assets/theme.zip`, read-only SQLite counts and the existing BI/forecast JSON and CSV exports. Run `python build_presentation.py --check` to validate presentation order, ownership, notes, source figures and estimated budget. Run `python build_presentation.py` to rebuild; keep a backup of any manual PowerPoint edits, since the builder regenerates its own deck. Edit the builder to make durable content/layout changes. The previous separate Student 5 three-slide file is retired. Full competitor analysis and the implementation plan remain in their English documents.
- Read BUSINESS_ANALYSIS.md, COMPETITOR_ANALYSIS.md, IMPLEMENTATION_PLAN.md and STUDENT_5_EXAM_SCRIPT.md. Follow STUDENT_5_DEMO.md and the retained team DEMO_RUNBOOK.md before the exam. The full estimate respects the team's 1,150,000 KZT cash envelope and adds hypothetical paid development; see the plan.
