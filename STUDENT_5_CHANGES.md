# Student 5 change register (final project baseline)
**Shointay Aigerim — CRM & Business Analysis Lead**

The original CRM integration was based on FBIS-final-main(1).zip; the current presentation-only revision uses the newer supplied FBIS-final-main (2).zip and preserves all subsequent teammate application and data changes. It does not revert to the older FBIS-main archive. Existing team application logic and dataset are preserved, including the SQLite schema, Promotions, order header discount fields, account authentication, multi-line cart, city-first store assignment, simulated payment, event history, inventory movement ledger, suppliers, purchase orders and goods receipt, BI/AI, and responsive design. No historical or team analytical files are replaced.

| File relative to project root | Change |
|---|---|
| app.py | Correct segment rule, shared CRM aggregation and global filters, full profile, customer/staff quote and code validation; uses current team tables and transaction. Staff consistency check and optional backup placement for isolated demo. |
| crm.py | New shared segment, phone match and active-promotion pricing policy. |
| static/index.html | Preserve team's catalogue, UI and all workflows; add eligible checkout preview, visible discount history, operator CRM, profiles, counts, valuable/repeat filters and pagination. |
| static/globals.css | Add scoped CRM checkbox styling; all existing design tokens and responsive rules retained. |
| test_app.py | Preserve all integration flows, correct two stale expectations (city-first routing and live customer count), isolate backup. |
| tests/test_crm.py | Eight new server-side regression tests. |
| tests/test_presentation.py | Five presentation build, ownership, validation, stale-data and overwrite-protection tests. |
| tests/test_ui.cjs | Live HTTP/application JavaScript fixture test. |
| .github/workflows/audit-checks.yml | Retain all existing CI steps and add CRM, JavaScript and presentation tests. |
| run_demo.py | Run the app on a disposable SQLite/backup copy. |
| README.md | Extend current README with CRM definitions, test/launch instructions and revised submission files. |
| TEAM_CONTRIBUTIONS.md | Record one slide per team member while retaining individual feature ownership. |
| DEMO_RUNBOOK.md | Synchronise the five-slide sequence with the 10-minute live-demo route; link Student 5 demonstration and disposable launch. |
| COMPETITOR_SOURCES.md | Retain existing source and market positioning; link five-criterion analysis. |
| BUSINESS_ANALYSIS.md | Problem-to-system mapping and quantitative CRM definitions. |
| COMPETITOR_ANALYSIS.md | Five-criterion comparison of direct Kazakhstan apparel retailers with sources. |
| IMPLEMENTATION_PLAN.md | Seven required periods, training, unchanged 1,150,000 KZT team envelope plus estimated paid labour, no ROI claim. |
| STUDENT_5_DEMO.md | Individual exam checklist for both CRM and logged-in customer promotion. |
| STUDENT_5_EXAM_SCRIPT.md | English speech and questions. |
| EXAM_PRESENTATION.pptx | Only exam deck: five slides, one per student. The previous three business slides and two BI/AI slides have been redistributed to five role-specific slides. Detailed business and BI/AI content remains in the notes and reports. |
| presentation_assets/theme.zip | Original team PowerPoint master/layout/theme resource, without active slide content. The obsolete standalone Student 5 deck is retired. |
| build_presentation.py | Rebuilds all five editable slides using the shared theme, SQLite and teammate BI/forecast outputs. Validates ownership, notes, source numbers and budget and protects unrelated presentations. |
| TEST_REPORT.md | Test evidence and limitations. |
| STUDENT_5_CHANGES.md | This register. |

The original business-case file remains unchanged. The earlier shared slide's 946,000 KZT figure and earlier competitor pair did not match the new project's business case and competitor research. The revised slide reflects the current team's 1,150,000 KZT one-store non-development budget and adds a separately labeled 4,800,000 KZT estimated paid-development scenario, for 5,950,000 KZT in total. Presentation notes explain the distinction.

This presentation-only update does not change `app.py`, `crm.py`, static customer UI, SQL data, forecasting code or integration tests. The sole presentation is `EXAM_PRESENTATION.pptx`. The archive preserves the latest team root; GitHub changes comprise the presentation, builder, template assets, presentation regression tests and synchronised documentation. Delete the obsolete `STUDENT_5_PRESENTATION.pptx` from the repository.
