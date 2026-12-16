# Student 5 integration and test report

**Base:** FBIS-final-main(1).zip, the latest team archive received on 16 December 2026. All server writes were executed against disposable SQLite copies. Python 3.12, Node.js 24 and Linux.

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
| Presentation | PASS. Three slides, editable tables and notes, file integrity/layout validation, cost arithmetic and visual render in Impress. Canonical and source deck bytes identical. |

## Commands actually run

| Command | Result |
|---|---|
| `python -m unittest tests.test_frontend tests.test_crm tests.test_presentation -v` | 30/30 methods passed (19 retained frontend acceptance, 8 CRM, 3 slide assembly/protection). |
| `python test_app.py` | ALL INTEGRATION TESTS PASSED. |
| `python validate_database.py` with QR_DB set to a temporary copy | DATABASE VALIDATION PASSED. |
| `node --check /tmp/rebase-app.js` (extracted application JS) | Passed. |
| `node tests/test_ui.cjs` | Passed: live HTTP with the actual inline JavaScript in a small DOM fixture, CRM counts, filtering and paging, profiles, VIP quote and saved discount, non-VIP full price and rejection. |
| `python build_presentation.py --check` | Passed; required slides, notes, estimate table and exact editable-source match. |
| `python run_demo.py` against a live local HTTP client | Passed: manager login, CRM baseline counts and isolated backup. The shipped database SHA-256 remained unchanged after exit. |
| Package mirror/hash checks and conflict-safe transfer | Passed on a fresh copy of the correct team baseline. A conflicting shared file prevents any transfer. |

The unmodified latest team integration test initially failed a store assignment assertion because it assumed highest stock regardless of city. The revised test calculates the expected store from the team's existing city-first routing rule. A second stale assertion compared CRM totals to the count before creating new customers; it now captures the current independent database count. No routing policy or CRM assertions were bypassed.

## Limitations

The local Chromium wrapper lacks the executable; full real-browser visual and mobile interaction checks remain a manual rehearsal step. The JavaScript fixture exercises the actual application code and server, not browser layout. The presentation was visually rendered in LibreOffice, not Microsoft PowerPoint. The tests emit an HTTP client deprecation warning but pass. GitHub Actions was extended in source and not run remotely. No public hosting, actual payments, QR+ integration or production security review was performed. The base SQLite file and all teammate-produced historical data are byte-identical to the final archive's input.
