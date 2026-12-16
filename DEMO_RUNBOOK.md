# 10-minute live demo — Qazaq Republic IS

**Story:** one shared system tracks a purchase from the customer account to stock reservation, payment, delivery, replenishment, dashboard and CRM. The single exam presentation has exactly five slides, one per student, in numbered role order. All operating records are simulated.

| Time | Presenter | Slide or demonstration |
|---:|---|---|
| 0:00–0:40 | Abilkaiyr | Slide 1: Qazaq Republic, the database, stock records and the ERP transaction. |
| 0:40–1:20 | Alibek | Slide 2: payment gate, delivery states, low stock and supplier replenishment. |
| 1:20–2:00 | Dastan | Slide 3: mobile shopping journey and role-based access. |
| 2:00–2:45 | Abdulaziz | Slide 4: four BI KPIs and four-week AI forecast. |
| 2:45–3:30 | Aigerim | Slide 5: CRM segments, automatic LOYAL10, competitors, rollout and estimated cost. |
| 3:30–4:45 | Dastan | Live mobile shop: log in, choose a variant and check out, then pay in My orders. Note order ID and assigned store. |
| 4:45–5:30 | Abilkaiyr | Show decreased stock, stock movement ledger and paid-sales totals for the order. |
| 5:30–7:00 | Alibek | Assigned store marks the order packed, shipped and delivered; show low-stock alert, create a PO and receive the goods. |
| 7:00–7:30 | Dastan | Refresh My orders: show delivered status. |
| 7:30–8:45 | Abdulaziz | Manager Dashboard: report-year values update after the demo payment, interpret KPI decisions, open AI forecast/purchasing recommendation and validation. |
| 8:45–9:50 | Aigerim | Manager CRM: counts and individual profile, repeat/value flags. In customer tab show automatic VIP quote and saved discount; explain non-VIP rejection. Full optional steps in STUDENT_5_DEMO.md. |
| 9:50–10:00 | All | Summarize one shared database; hand over to questions. |

## Setup and rehearsal

1. Run `python -m pip install -r requirements.txt`, `python build_presentation.py --check`, and `python test_app.py` before the exam.
2. Launch a disposable copy with `python run_demo.py` and browse http://127.0.0.1:8000. Use separate browser profiles or tabs with independent sessions for customer, manager and store. Rehearse the exact order/city/variant and note stock before checkout. Keep customer and manager views ready; do not open long analytical reports in the timed slot.
3. Use the seeded VIP customer `customer / customer123` for the integrated story so the same order shows LOYAL10; the test mode never charges money. A newly registered customer is New and cannot use LOYAL10. Register a fresh account during rehearsal, and optionally show the rejection if time allows.
4. Use the exact assigned store shown in My orders (e.g. `store04 / store04`); the store account is not always store01. Select an actual low-stock row with a supplier and use its suggested quantity.
5. Sign in as `manager / manager123` for full CRM, dashboard, supplier and forecast access. Start early so forecast model training completes. If time is short, demonstrate the actual core story before optional features.
6. All participants should answer questions about their own part and at least one other module. Full English notes and the complete business comparison, seven-stage plan and cost estimates remain in the documentation and slide speaker notes. No extra slides are needed for the team's agreed presentation format.

## Important statements

- Data and supplier lead times are synthetic. Payment is simulated; no real card or wallet transaction occurs.
- AI forecasting supports planning using the shared database; it does not automatically issue purchase orders. Forecasts are estimates, not guaranteed sales. The implementation budget is also an estimate, not actual company spending.
- No real courier, payment or external marketplace integration exists. The application is a university prototype. Actual mobile-browser interaction and timing must be rehearsed before the defence.
