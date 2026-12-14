Qazaq Republic — Business Information System

Start with README.md for setup, demo accounts, implemented features, limitations and the defence walkthrough.

Quick start:
  python -m pip install -r requirements.txt
  uvicorn app:app --reload

Open http://127.0.0.1:8000.

Run the integration checks:
  python test_app.py

Submission files:
  EXAM_PRESENTATION.pptx — 3-slide final exam presentation
  TEAM_CONTRIBUTIONS.md — team contribution split
  DEMO_RUNBOOK.md — 10-minute defence walkthrough
  BUSINESS_CASE_SUMMARY.md — financial assumptions and scenario
  VALIDATION_NOTES.md — requirement cross-check and caveats

All operational data are synthetic. Payments are test-mode only. This is an
academic prototype, not a production-ready commerce platform. See README.md
for security, integrations and other scope limitations.

Database owner documentation: DATABASE_DESIGN.md
Run python validate_database.py to check row counts, foreign keys, order totals, SQLite integrity and inventory ledger reconciliation.
Abilkaiyr Data & ERP defence notes: ABILKAIYR_DEFENSE_NOTES.md
ERP-specific SQL examples: data/erp_queries.sql
