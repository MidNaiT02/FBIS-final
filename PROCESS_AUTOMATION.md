# Process & Supply Chain — how automation reduces operational delays

Owner: Kurbanaliyev Alibek (Process & Supply Chain Lead). Figures: `figures/fig_bpmn_asis.png`, `figures/fig_bpmn_tobe.png`, `figures/fig_supplychain.png`, `figures/fig_valuechain.png`. Regenerate the first three with `python process_diagrams.py`.

> The AS-IS process is an assumption for the project simulation (a typical manual small-retailer routine). It is not a verified description of Qazaq Republic's real operations, and no time savings below are measured values.

## 1. AS-IS — how the company works without the system

Orders arrive by phone, messenger or in store and are written in a notebook or spreadsheet. The operator phones the store to ask whether the item is in stock, asks the customer to pay by bank transfer and checks the receipt by hand, then the store packs the parcel and a courier delivers it. Status messages and stock numbers are updated later by hand. Replenishment starts only when someone counts stock, notices a shortage, phones or e-mails a supplier, and finally re-types the received quantity.

| # | Delay or risk | Why it happens |
|---|---|---|
| 1 | Customer waits for a stock answer | Stock is held in several places and checked by phone |
| 2 | Payment confirmation is slow | Receipt is verified by a person |
| 3 | Status and stock are out of date | Updates are typed after the fact, so overselling is possible |
| 4 | Stock-outs are found late | Shortage is noticed only at the next manual count |
| 5 | Replenishment is slow and error-prone | Supplier, quantity and date are agreed ad hoc, then re-typed |

## 2. TO-BE — how the prototype works

One shared database drives the whole flow (see the TO-BE and supply-chain figures).

| Step | What the system does automatically |
|---|---|
| Order placed | Checks stock for the whole cart, chooses a store that has everything, reserves the units and sets status `new`; a history row is written |
| Payment | Test-mode payment sets `payment_status = paid`; unpaid orders cannot be packed |
| Fulfilment | Only the next valid status is accepted (`new → packed → shipped → delivered`); store staff see and change only their own store's orders; each change stores a timestamp and an `OrderStatusHistory` row |
| Cancellation | Allowed only for `new` or `packed`; reserved units return to stock in the same transaction and a ledger row is written |
| Low stock | Any variant with `stock ≤ reorder level` appears in the alert list immediately after a sale |
| Reorder suggestion | System proposes a quantity (`max(2 × reorder level − stock, reorder level)`), the supplier and its delivery days |
| Purchase order | One click creates a PO (one supplier, one or many lines) with an expected delivery date and cost |
| Goods receipt | Receiving the PO adds the quantity to the store inventory, writes a stock-ledger row and closes the PO; a second receipt is refused |

## 3. Where the delays go away

| AS-IS delay | TO-BE mechanism | Effect |
|---|---|---|
| 1 Phone stock check | Stock lookup and store assignment inside the order transaction | Answer is immediate; no waiting for a phone call |
| 2 Manual payment check | Payment state is a field that the workflow tests | No human verification step; packing is blocked until paid |
| 3 Late updates | Status change and stock change happen in the same transaction and are logged | Data is current; overselling is prevented because stock is reserved at order time |
| 4 Late shortage discovery | Alert is computed from live stock against the reorder level | Shortage is visible the moment it happens, not at the next count |
| 5 Ad hoc replenishment | Suggested quantity + supplier + lead time, PO and receipt in the same system | Decision takes one screen; no re-typing; inventory rises automatically on receipt |

## 4. Supply chain workflow (`fig_supplychain.png`)

Low-stock alert → suggested reorder quantity, supplier and lead time → manager or store reviews and creates a purchase order (`ordered`, with expected date) → supplier delivers within the lead time → goods are received (`received`) → stock increases and the alert clears.

## 5. Limits to state honestly

- Stock alerts are in-app only; no e-mail, SMS or push notification is sent.
- Suppliers, contacts and lead times are synthetic sample data; no supplier or courier API is connected.
- The system does not place purchase orders by itself; a person confirms each one.
- Payment is simulated.
