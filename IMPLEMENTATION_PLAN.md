# 12-month introduction plan and cost estimates

**Scope:** one selected store and its online-order workflow. This is a university proposal, not actual Qazaq Republic expenditure, an approved budget or a supplier quotation. Retain the team's one-store estimate of 1,150,000 KZT in BUSINESS_CASE_SUMMARY.md, which excludes paid software-development labour. For the assignment's full economic cost, add an illustrative paid development estimate of 4,800,000 KZT.

## Rollout schedule

| Period | Activity | Deliverable / acceptance |
|---|---|---|
| Months 1–2 | Business analysis and requirements | Interview retail staff, map checkout and stock hand-offs, agree definitions and requirements, confirm data ownership, QR+ policy and pilot success metrics. |
| Months 3–4 | Database and ERP implementation | Reconcile variant and opening-stock records, review permissions and database constraints, confirm ledger, migration rehearsal and backup restore. |
| Months 5–6 | E-commerce and CRM implementation | Connect catalogue, cart, account identity, price preview and order/payment records. Pass 0–3 delivery boundary tests and restricted-code tests. |
| Months 7–8 | Supply chain integration | Test stock reservations, cancellation, suppliers, reorder guidance, purchase-order receipt and shipment event reconciliation. |
| Months 9–10 | BI and AI implementation | Match revenue and order aggregates to source records, compare four-week model predictions to hold-out baselines, verify stock and purchasing recommendations. |
| Month 11 | Staff training and testing | Four role-based workshops, UAT, access checks and rollback rehearsal; fix critical defects before launch. |
| Month 12 | Deployment and evaluation | Introduce the pilot at one store, monitor daily stock/order discrepancies, evaluate operating evidence and plan a 90-day retention follow-up. |

## Year-one planning estimate (KZT)

| Cost category | Basis of estimate | KZT |
|---|---|---:|
| Software development | 600 hours × 8,000 KZT | 4,800,000 |
| Hosting and maintenance | Team envelope: 360,000 hosting/backups + 90,000 domain/TLS/monitoring | 450,000 |
| Employee training | Team change and training allowance: four workshops × 37,500 | 150,000 |
| Data migration | Portion of team preparation/migration/UAT allowance; 15 hours × 8,000 | 120,000 |
| Technical support | Remaining UAT/launch support allowance; 7.5 hours × 8,000 | 60,000 |
| One-store device/barcode setup | Team planning allowance | 220,000 |
| Contingency | Team planning allowance | 150,000 |
| **Full pilot estimate** | **Sum of seven lines** | **5,950,000** |

The final slide combines devices and contingency into 370,000 KZT. The last six lines sum to the team's unchanged **1,150,000 KZT** non-development envelope. Student-built option: 1,150,000 KZT cash planning estimate, excluding paid development. If the work is paid, the equivalent first-year estimate becomes 5,950,000 KZT. The team's year-two operating estimate remains 450,000 KZT for hosting, backup, domain and monitoring. VAT, major hardware replacement, national rollout, commercial ERP licenses and a full production security programme are excluded. Development hours are an illustrative blended rate, not a vendor quote, and cover adapting the existing prototype and testing. Obtain estimates and approve scope before procurement.

## Staff training

| Workshop | Audience | Practical acceptance |
|---|---|---|
| Checkout and CRM | Customer service and operators | Create account/order, show VIP price, reject unauthorized code and review profile. |
| Order fulfilment | Store teams | Verify test payment, pack, ship, deliver and cancel correctly. |
| Stock and purchasing | Store and ERP staff | Check variant stock, reconcile movement ledger and receive a purchase order. |
| BI, forecast and support | Managers and system owner | Reconcile KPI totals, interpret forecast ranges, create backup and escalate an incident. |

All participants practise on a disposable dataset, complete key tasks and retry missed steps. Require sign-off, zero critical defects, a successful restore rehearsal and no material ledger mismatch. Before any real customer pilot, replace demo accounts and simulated payments, verify identity and retention/consent practices, approve the interaction with QR+ and integrate the actual channels. Compare operating metrics at launch and repeat behaviour only after a full observation window. No ROI or payback is claimed; see BUSINESS_CASE_SUMMARY.md.
