# Student 5 integration and test report

**Current base:** FBIS-final-main (2).zip, the latest team archive supplied on 16 December 2026. The original CRM integration used the preceding team archive. The presentation-only revision retains the latest application, CRM, BI/AI and database changes. Checks were executed on an extracted disposable copy; the supplied database bytes are preserved in the deliverable. Python 3.12, Node.js 24 and Linux.

| Check | Observed result |
|---|---|
| Existing segmentation | PASS after correction. New 1,296 (0 deliveries), Regular 5,946 (1–2), VIP 258 (3+), total 7,500. |
| Spending, repeat, value and frequency | PASS. 1,232 repeat buyers and 624 valuable buyers; independently calculated cutoff 84,600 KZT. Customer 009 140,100 KZT, Customer 003 29,700 KZT. Delivered order count and recent deliveries increase only at delivery. |
| Profile and history | PASS. Search, filters, page clamping, profile data, canceled history, both channels and stored code/discount/subtotal/total. |
| Authenticated promotion | PASS. Multi-line cart for seeded VIP account: 19,800 − 1,980 = 17,820 KZT. Correct price also stored in payment. Alternate recipient name/phone cannot change account eligibility. |
| New and Regular restrictions | PASS. Explicit LOYAL10 receives 403 at preview and order creation, including tampered customer ID/segment. No orders written. Unknown/inactive code rejected; no offer shown when inactive. |
| Status, refund and stock | PASS. Third delivery qualifies for the next order; concurrent cancellation succeeds once, records a single stock restoration and retains discount/refund history. Insufficient stock creates no order. |
| Staff matching | PASS. Normalized profile name and phone checked at preview and creation; mismatch/duplicate phone rejected. |
| Roles | PASS. Manager/operator access CRM; customer and store cannot access full CRM, store cannot quote. Existing store-specific history remains limited. |
| Original team regression | PASS. All integration checks executed, covering multi-item cart and payment, store permissions, ledger, inventory, suppliers, multi-line POs/receipt, dashboard, ERP, AI forecast, audit/backup and session access. |
| Database | PASS. After migration on copy: 19 application tables, 1,680 inventory movement rows; integrity OK, no foreign-key, payment, ledger, or order-total reconciliation violations. |
| Presentation | PASS. Exactly five editable slides, five distinct owners in team order, speaker notes, linked package integrity, source figures and estimated budget verified. All five slides were rendered and visually inspected in LibreOffice Impress. The former separate three-slide Student 5 deck is retired. |

## Commands actually run

| Command | Result |
|---|---|
| `python -m unittest tests.test_frontend tests.test_crm tests.test_presentation -v` | 32/32 methods passed (19 frontend acceptance, 8 CRM, 5 presentation build/ownership/stale-data/protection). |
| `python test_app.py` | ALL INTEGRATION TESTS PASSED. |
| `python validate_database.py` on the extracted disposable project copy | DATABASE VALIDATION PASSED. |
| `node tests/test_ui.cjs` | Passed: live HTTP with the actual inline JavaScript in a small DOM fixture, CRM counts, filtering and paging, profiles, VIP quote and saved discount, non-VIP full price and rejection. |
| `python build_presentation.py --check` | Passed; five owners, speaker notes, source ERP/CRM counts, BI/forecast data and estimate notes verified. Fresh build and stale-data cases passed. |
| Source archive vs final archive | Latest application, static UI, forecasting code, database and all analytical data are byte-identical; only presentation and associated documentation/tests/assets changed. |

During the earlier CRM integration, the original team integration test initially failed a store assignment assertion because it assumed highest stock regardless of city. The revised test calculates the expected store from the team's existing city-first routing rule. A second stale assertion compared CRM totals to the count before creating new customers; it now captures the current independent database count. No routing policy or CRM assertions were bypassed.

## Limitations

The local Chromium wrapper lacks the executable; full real-browser visual and mobile interaction checks remain a manual rehearsal step. The JavaScript fixture exercises the actual application code and server, not browser layout. The presentation was visually rendered in LibreOffice, not Microsoft PowerPoint. The tests emit an HTTP client deprecation warning but pass. GitHub Actions was not run remotely; the updated presentation tests and existing regression commands passed locally. No public hosting, actual payments, QR+ integration or production security review was performed. The base SQLite file and all teammate-produced historical data are byte-identical to the final archive's input.
