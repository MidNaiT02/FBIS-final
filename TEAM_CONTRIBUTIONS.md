# Team contributions — Qazaq Republic Information System

| Student | Role | Main responsibility and evidence in the system |
|---|---|---|
| **Akzhigitov Abilkaiyr** | Data & ERP lead | Shared SQLite database, ERD and data dictionary, synthetic sample-data generation, FK/unique/check integrity, indexes and migrations, atomic order-to-stock transactions, live ERP sales/stock summaries, stock movement ledger, database validator and database README documentation. |
| **Kurbanaliyev Alibek** | Process & supply chain | Order-status workflow, stock alerts, reorder suggestions, supplier directory, purchase orders and goods receipt. |
| **Baigaliyev Dastan** | Customer side & roles | Responsive customer catalogue and cart, registration, test-mode checkout, order tracking, and role-based access/screens. |
| **Bakhramov Abdulaziz** | BI & AI | Live management dashboard (four KPIs with decision notes, sales trend, product/category performance, inventory pressure), SQLite-based four-week Ridge demand forecast with 80% ranges and purchasing recommendations, 1–4 week hold-out validation against baselines, analysis figures, slide 4 (both BI and AI) and `BI_AI_REPORT.md`. |
| **Shointay Aigerim** | CRM & business/presentation | CRM profiles, delivery-based segments, spending and frequency, valuable/repeat flags, automatic VIP pricing in customer and staff checkout, saved discounts, CRM tests, verified competitor analysis, slide 5 (CRM, competitors and 12-month plan), presentation coordination and exam materials. |

## Exam presentation ownership

| Slide | Presenter | Content |
|---:|---|---|
| 1 | Akzhigitov Abilkaiyr | Company context, shared SQLite and ERP |
| 2 | Kurbanaliyev Alibek | Order lifecycle and supply chain |
| 3 | Baigaliyev Dastan | E-commerce, mobile journey and roles |
| 4 | Bakhramov Abdulaziz | Four BI KPIs and AI forecast |
| 5 | Shointay Aigerim | CRM, automatic VIP promotion, competitors and estimated rollout |

## Cross-learning for the defence

- Abilkaiyr ↔ Alibek: database tables, inventory transaction and purchase-order receipt.
- Dastan ↔ Aigerim: customer journey, customer history and VIP promotion.
- Abdulaziz ↔ Abilkaiyr: dashboard calculations, source tables and forecast input data.
- Before the defence, each student should make one small change in the paired member's feature and explain the resulting data flow.

## Team structure

The project is divided among five members, each with a defined module and cross-learning partner. See the table above for ownership and supporting implementation evidence.
