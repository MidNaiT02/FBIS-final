# 10-minute live demo — Qazaq Republic IS

**Story:** a customer buys a clothing item online; the store reserves and fulfils the order; the system flags low stock; the manager replenishes it and checks the effect in BI/AI/CRM.

| Time | Presenter | Demonstration |
|---:|---|---|
| 0:00–0:45 | Aigerim | Introduce Qazaq Republic and the three problems: online revenue opportunity, fulfilment/stock visibility and repeat-customer retention. Clarify that project data are simulated. |
| 0:45–2:15 | Dastan | Register or sign in as `customer / customer123`; browse the catalogue; select a product size/colour; add it to the cart; place the order; open My orders; confirm the assigned store and pay with the test card option; show order tracking. |
| 2:15–3:30 | Alibek | Sign out and sign in as the store assigned in the order response (e.g. `store04 / store04`); open Orders; advance new → packed → shipped → delivered. Explain the state transition and payment check. |
| 3:30–5:00 | Abilkaiyr | Show Stock check and the inventory reduction for the ordered variant. Open the Low stock view and explain the supplier, lead time and suggested reorder quantity. |
| 5:00–6:30 | Alibek | Create a purchase order from a low-stock row; open Purchase orders; receive goods; return to Stock check to show the stock increase. |
| 6:30–7:45 | Aigerim | Open CRM; explain New 0 / Regular 1–2 / VIP 3+ delivered orders, valuable and repeat filters, individual history and spending. Show the customer-facing automatic LOYAL10 preview and saved discount. For the complete Student 5 script see STUDENT_5_DEMO.md. |
| 7:45–9:15 | Abdulaziz | Open Dashboard (Report year = slide 3 figures plus the order just paid); interpret the four KPIs (total revenue, total orders, AOV, low-stock products) and their decisions; the customer's paid order is already included. Show sales trend and inventory pressure. Open AI forecast; read the business recommendation, show a category's forecast with its 80% range, the purchasing plan and the validation (about 16% lower error than the naive rule). Details: `ABDULAZIZ_DEFENSE_NOTES.md`. |
| 9:15–10:00 | All | Summarize the shared database and hand over to Q&A. Each member should answer one question about their feature and one about a different module. |

## Demo setup

1. Install dependencies and start the server: `python -m pip install -r requirements.txt` then `uvicorn app:app --reload`.
2. Check the server is available at `http://127.0.0.1:8000` and run `python test_app.py` before the defence.
3. The seeded customer account includes prior store-purchase history. My orders now shows both online and store-channel purchases. Register a fresh customer for a clean end-to-end order demonstration.
4. The My orders card displays the assigned store name, city and `storeNN` account. Use that exact store account for fulfilment; do not assume the order goes to store01.
5. For the replenishment demonstration, select a low-stock row with a supplier shown and use its suggested quantity.
6. Use Manager credentials only for the manager dashboard, CRM, suppliers, purchase orders, AI forecast and audit log.

## Important statements to make accurately

- Payment is simulated; no real card or wallet transaction occurs.
- Data and supplier lead times are synthetic examples, not Qazaq Republic's verified records.
- The demand forecast reads delivered order lines from the shared SQLite database and reports four-week validation metrics against a seasonal-naive baseline; it supports planning and does not automatically issue purchase orders.
- The supplier contacts are placeholders, and no courier, marketplace or payment-provider API is integrated.

## Disposable exam session

For a repeatable demonstration, use `python run_demo.py` instead of a persistent server. The launcher uses a temporary copy and discards new orders and backups after the session ends.
