# Alibek Kurbanaliyev — Process & Supply Chain Defence Notes

**Role:** Process & Supply Chain Lead
**Presentation:** Slide 2 (0:40–1:20); combined lifecycle and replenishment demo 5:30–7:00. Rehearse the essential steps in this slot; the longer detail below is for practice and questions.
**Module ownership:** order lifecycle, order history, cancellation, low-stock alerts, reorder suggestions, supplier directory, purchase orders, goods receipt, staff operational screens, process diagrams.

## 1. What I implemented

| Area | Implementation (file `app.py` unless noted) |
|---|---|
| Order lifecycle | `PATCH /api/orders/{id}/status`: `new → packed → shipped → delivered`; any skip returns 409 |
| Payment gate | Customer orders start `payment_status = pending`; packing an unpaid order returns 409 |
| Authorisation | Roles `store`, `manager`, `operator` may change status; a store sees only its own orders (403 otherwise); customers cannot change status |
| Pending orders | `GET /api/orders?status=new` (staff Orders screen) |
| Cancellation | Only `new` or `packed`; reserved stock is restored in the same transaction and a ledger row `order_cancellation` is written |
| Order history | Table `OrderStatusHistory` + `GET /api/orders/{id}/history` (created, payment, each status change, cancellation, with time and user) plus `packed_at / shipped_at / delivered_at` |
| Suppliers | `GET /api/suppliers`: name, city, contact, delivery days, product count (20 suppliers) |
| Low-stock alert | `GET /api/low-stock`: `stock_qty ≤ reorder_level`, with supplier and delivery days |
| Reorder suggestion | `suggested_reorder_qty = max(2 × reorder_level − stock, reorder_level)` |
| Purchase order | `POST /api/purchase-orders`: one supplier, one line (`variant_id`, `quantity`) or many (`items[]`); expected date = today + supplier delivery days |
| Goods receipt | `PATCH /api/purchase-orders/{id}/receive`: stock += quantity for every line, ledger row `purchase_receipt`, PO → `received`; second receipt returns 409 |
| Documentation | `PROCESS_AUTOMATION.md`, `figures/fig_bpmn_asis.png`, `fig_bpmn_tobe.png`, `fig_supplychain.png`, `fig_valuechain.png`; generator `process_diagrams.py` |
| Tests | Order/status/history/cancel/PO blocks in `test_app.py` |

## 2. Exam demo (my two slots in `DEMO_RUNBOOK.md`)

### Slot A — order lifecycle (about 1 min 15 s)
1. Customer has just placed an order; note the `store_id` returned (do not assume store 01).
2. Sign in as `storeNN / storeNN` for that store. Open **Orders**; the order is `new`, payment `paid` (the customer paid in Dastan's step).
3. Press **Mark packed**, then **shipped**, then **delivered**. Say: each step is one allowed transition, timestamps are stored and a history row is written.
4. Optional proof: try to jump `new → shipped` (API returns 409) or sign in as another store (403).

### Slot B — replenishment (about 1 min 30 s)
1. Open **Low stock**. Pick a row with a supplier. Say its numbers aloud, for example: stock 0, minimum 3, suggested reorder 6, supplier Silk Road Apparel, 2 days.
2. **Create purchase order** from that row with the suggested quantity. Open **Purchase orders**: status `ordered`, expected date, estimated cost.
3. Note the current stock in **Stock check** for this store and variant.
4. Press **Receive**. PO becomes `received`. Return to **Stock check**: stock increased by exactly the ordered quantity; the row leaves the low-stock list if stock is now above the minimum.

Fallback if the UI fails: `GET /api/low-stock` → `POST /api/purchase-orders` → `PATCH /api/purchase-orders/{id}/receive` → `GET /api/stock?variant_id=…` (Swagger at `/docs`).

## 3. Speech (about 60 seconds)

"I own the operational side. Before the system, an order lived in a notebook; staff phoned the store to check stock, payment was checked by hand and shortages were noticed only at a stock count. In the prototype one database drives the whole process. An order reserves stock, payment unlocks packing, and staff move it one valid step at a time: packed, shipped, delivered. Every change is timestamped and logged, a store can touch only its own orders, and a cancellation puts the stock back in the same transaction. For supply, the system compares live stock with the minimum, shows a low-stock alert with a suggested quantity, supplier and lead time, creates a purchase order, and when goods are received the inventory increases automatically and the alert clears. Suppliers, lead times and payments are simulated for the project."

## 4. Likely questions and answers

| Question | Answer |
|---|---|
| Why is payment not a status in the chain? | Payment is a separate field (`payment_status`) because it can be pending while the order exists; the rule is that packing requires `paid`. The visible flow is new → packed → shipped → delivered, with the payment gate before packing. |
| How do you stop invalid transitions? | `NEXT = {new: packed, packed: shipped, shipped: delivered}`; any other target returns 409. Cancellation is allowed only from `new` or `packed`. |
| How do you prevent unauthorised changes? | `need(user, …)` checks the role; store staff are compared with the order's `store_id`; customers have no access to the status endpoint. |
| What happens on cancel? | One transaction: stock back into `Inventory`, ledger row `order_cancellation`, status `cancelled`, history and audit rows. Delivered or shipped orders cannot be cancelled; returns are a separate feature. |
| Where is the order history? | `OrderStatusHistory` (event, from, to, time, user, note) and the order timestamps; `GET /api/orders/{id}/history`. Orders created before this table existed are rebuilt from the timestamps. |
| How is the reorder quantity calculated? | `max(2 × minimum − current, minimum)`: restore stock to twice the minimum. It is a rule of thumb, not a forecast. The AI forecast (Abdulaziz) is a separate planning tool. |
| Which supplier is recommended? | The list shows suppliers that supply the product, ordered by stock and then by delivery days, so the fastest is first. Price is not weighed automatically. |
| What does a purchase order contain? | Supplier, store, status, creation and expected dates, and one or more lines (variant, quantity, unit cost). All lines belong to one supplier. |
| Can a PO be received twice? | No, only `ordered` POs can be received (409 otherwise), so stock cannot be inflated by a double click. |
| What if the supplier does not supply that product? | The API returns 400 for that supplier and variant. |
| How does receiving update inventory? | In one transaction: for each line stock is increased, a `purchase_receipt` ledger row is written, PO becomes `received`. |
| Can the system order automatically? | No. It suggests; a person creates the PO. Automatic ordering and supplier APIs are future work. |
| Are alerts sent to someone? | Only shown in the app. E-mail, SMS and push are not implemented. |
| Is the data real? | No. Orders, stock, suppliers and lead times are synthetic. |
| How does automation reduce delays? | See `PROCESS_AUTOMATION.md`: stock check, payment gate, status/stock updates and shortage detection happen inside the system instead of by phone and re-typing. |

## 5. Cross-learning with Abilkaiyr (database ↔ purchase-order receipt)

Be ready to explain the data flow and to make one small change in his area, for example:
- Show `InventoryMovements` after a receipt: `SELECT * FROM InventoryMovements WHERE reference_type='purchase_order' ORDER BY movement_id DESC LIMIT 5;`
- Explain why `stock_before + quantity_delta = stock_after` and why the ledger cannot be edited or deleted (database triggers).
- Small change idea: add a `CHECK`-style rule or SQL view such as "stock value per store", then show it updating after a receipt.

Questions I should expect about his part: what the primary and foreign keys of `PurchaseOrders` and `PurchaseOrderItems` are, how `Inventory` is linked to `ProductVariants` and `Stores`, and what `validate_database.py` checks.

## 6. Honest limits

- Customer order flow, store assignment and the ledger were built by teammates; my module uses them.
- Staff credentials are demo accounts; sessions are in-memory tokens.
- The staff screen does not yet show the history timeline; it is available through the API (`/docs`).
- A PO cannot be edited or cancelled after creation.
- Five-person team: the instructor's approval for the size must be shown (see `TEAM_CONTRIBUTIONS.md`).

## 7. Commands to rehearse

```bash
python -m pip install -r requirements.txt
uvicorn app:app --reload          # http://127.0.0.1:8000  (docs at /docs)
python test_app.py                # ALL INTEGRATION TESTS PASSED
python validate_database.py
python process_diagrams.py        # redraw AS-IS, TO-BE and supply-chain figures
```
