# Student 5 change register (final project baseline)
**Shointay Aigerim — CRM & Business Analysis Lead**

This revision is based only on the supplied FBIS-final-main(1).zip. It does not revert to the older FBIS-main archive. Existing team application logic and dataset are preserved, including the SQLite schema, Promotions, order header discount fields, account authentication, multi-line cart, city-first store assignment, simulated payment, event history, inventory movement ledger, suppliers, purchase orders and goods receipt, BI/AI, and responsive design. No historical or team analytical files are replaced.

| File relative to project root | Change |
|---|---|
| app.py | Correct segment rule, shared CRM aggregation and global filters, full profile, customer/staff quote and code validation; uses current team tables and transaction. Staff consistency check and optional backup placement for isolated demo. |
| crm.py | New shared segment, phone match and active-promotion pricing policy. |
| static/index.html | Preserve team's catalogue, UI and all workflows; add eligible checkout preview, visible discount history, operator CRM, profiles, counts, valuable/repeat filters and pagination. |
| static/globals.css | Add scoped CRM checkbox styling; all existing design tokens and responsive rules retained. |
| test_app.py | Preserve all integration flows, correct two stale expectations (city-first routing and live customer count), isolate backup. |
| tests/test_crm.py | Eight new server-side regression tests. |
| tests/test_presentation.py | Three presentation assembly/validation and overwrite-protection tests. |
| tests/test_ui.cjs | Live HTTP/application JavaScript fixture test. |
| .github/workflows/audit-checks.yml | Retain all existing CI steps and add CRM, JavaScript and presentation tests. |
| run_demo.py | Run the app on a disposable SQLite/backup copy. |
| README.md | Extend current README with CRM definitions, test/launch instructions and revised submission files. |
| TEAM_CONTRIBUTIONS.md | Update only Student 5 ownership row. |
| DEMO_RUNBOOK.md | Retain team timed route; improve CRM section, link Student 5 demonstration and disposable launch. |
| COMPETITOR_SOURCES.md | Retain existing source and market positioning; link five-criterion analysis. |
| BUSINESS_ANALYSIS.md | Problem-to-system mapping and quantitative CRM definitions. |
| COMPETITOR_ANALYSIS.md | Five-criterion comparison of direct Kazakhstan apparel retailers with sources. |
| IMPLEMENTATION_PLAN.md | Seven required periods, training, unchanged 1,150,000 KZT team envelope plus estimated paid labour, no ROI claim. |
| STUDENT_5_DEMO.md | Individual exam checklist for both CRM and logged-in customer promotion. |
| STUDENT_5_EXAM_SCRIPT.md | English speech and questions. |
| EXAM_PRESENTATION.pptx | Revised three-slide business section; original source contained only these three topic slides. No technical/student slides were deleted. |
| STUDENT_5_PRESENTATION.pptx | Identical editable three-slide source and separate presentation. |
| build_presentation.py | Updated portable Python builder assembles and validates the submitted editable source, avoiding accidental overwrite of a different deck. The prior builder described outdated marketplace/budget inputs; the new source uses verified direct competitors and the team's current budget. |
| TEST_REPORT.md | Test evidence and limitations. |
| STUDENT_5_CHANGES.md | This register. |

The original business-case file remains unchanged. The earlier shared slide's 946,000 KZT figure and earlier competitor pair did not match the new project's business case and competitor research. The revised slide reflects the current team's 1,150,000 KZT one-store non-development budget and adds a separately labeled 4,800,000 KZT estimated paid-development scenario, for 5,950,000 KZT in total. Presentation notes explain the distinction.

Package folders: FULL_PROJECT contains the full revised project. GITHUB_UPDATE contains exactly the files in this register. PRESENTATION mirrors both decks and builder. DOCUMENTATION mirrors the Student 5 and updated team coordination documents, with a conflict-safe update helper and hash verifier. GITHUB_INSTRUCTIONS.md is the personal Russian instruction. No database, generated analysis outputs, backups, caches or new credentials belong in the update.
