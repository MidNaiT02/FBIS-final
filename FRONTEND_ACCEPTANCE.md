# Frontend Acceptance and Known Verification Limits

## Application surface

The application is served from `static/index.html` by the existing FastAPI backend. Customer, store and manager views continue to use the same `/api/*` routes and shared SQLite database.

## Verified in source and static tests

- The customer catalogue renders the CSS garment artwork and keeps the catalogue before the cart on narrow screens.
- Cart quantities are checked against the maximum quantity available at a single store. The server still performs the authoritative multi-line stock check at order creation.
- Checkout creates a pending order first. The customer sees the assigned store and pays from **My orders**; payment remains simulated.
- **My orders** includes online and store-channel purchase history, assigned store information, manual refresh and customer return requests. It does not redraw automatically while a payment selector is open.
- Store staff can manually adjust their own store's stock; the backend records the adjustment in the inventory movement ledger.
- Orders and purchase orders are grouped by their parent record, with item lines nested underneath.
- Low-stock and CRM feedback containers appear before long tables. CRM summary counts cover all customers, while the visible customer table is capped at 100 rows.
- Reduced-motion and high-contrast styles remain present. The responsive CSS does not reverse the catalogue/cart order on mobile.
- The visual tokens use a Qazaq Republic retail palette with ink, paper, amber, rose and teal terminology.

## Test commands

Run from the repository root:

```bash
python -m unittest tests.test_frontend -v
python test_app.py
python validate_database.py
```

The frontend suite contains 19 static acceptance tests. The integration script uses a temporary database copy and exercises API permissions, order/payment/refund states, customer segmentation, multi-item grouping, supplier selection, replenishment, stock ledger reconciliation, SQLite-backed forecasting, BI endpoints and backups.

## Browser checks still required on the deployment machine

Static tests are not a substitute for exercising the rendered application in a real browser. Before the defence, verify:

1. Layout at 1440px, 768px, 390px and 320px widths.
2. Keyboard navigation from the skip link through authentication, navigation and forms.
3. Customer order creation, assigned-store display, pending payment and successful payment.
4. Store fulfilment, manual inventory adjustment, purchase-order receipt and stock reconciliation.
5. Customer return request, manager CRM history and four-week AI forecast.
6. Reduced-motion mode and browser accessibility inspection.
7. Lighthouse and Core Web Vitals, recording measured values rather than estimates.

No Lighthouse scores or production-grade accessibility certification are claimed by this repository.
