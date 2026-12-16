# Submission validation notes

## Requirements cross-check

- The prototype uses one FastAPI application and one shared SQLite database for customer orders, store inventory, supply chain, CRM, BI and forecasting.
- The startup migration ensures the catalogue includes at least 20 products and 20 suppliers. Customer, order and inventory tables also satisfy the project row minimums.
- Required areas are represented: ERP/core data, order fulfilment, supply chain, CRM, customer e-commerce, role-based views, BI dashboard and AI-assisted demand forecasting.
- Abilkaiyr's database/ERP deliverables include a documented ERD, transactional stock updates, live ERP sales totals, an append-only stock movement ledger and a database validator.
- The five-member contribution split is documented in TEAM_CONTRIBUTIONS.md.

## Important scope and evidence limits

- **Company evidence:** operational records and headline KPIs are synthetic. They demonstrate calculations and workflows, not Qazaq Republic's actual performance. Obtain company interviews or internal records before presenting figures as real business facts.
- **Competitors:** direct apparel competitors are compared using public customer-facing pages for LC Waikiki, Zara and Befree. Kaspi and Wildberries are treated as marketplace channels, not apparel brands. Public sources do not establish competitors' internal ERP architecture.
- **Financial case:** the 1.15M KZT / one-store pilot budget is an illustrative planning envelope. It is not a quote and excludes paid software-development labour and VAT. No ROI or payback period is claimed without company-confirmed inputs.
- **AI:** the forecast is recalculated from delivered order lines in SQLite. Its four-week error is compared with a seasonal-naive baseline; the model must not be presented as superior when its measured MAE is higher.
- **Production security:** staff demo credentials remain hard-coded for classroom use. Payments, courier, email/SMS and marketplace integrations are not live. Production deployment requires a hashed staff-account store, persistent session management, CSRF protection, HTTPS, rate limiting, secret management, monitoring and a security review.

## Test status

The repository includes an automated GitHub Actions regression workflow. Read the workflow result for the audit branch; do not infer a passing result merely from the presence of test files. Run these commands locally before the defence:

    python -m unittest tests.test_frontend -v
    python test_app.py
    python validate_database.py

The integration script uses a temporary database copy. The validator checks row minimums, SQLite integrity, foreign keys, domain anomalies, payment-ledger consistency, order totals and inventory-ledger reconciliation. Browser rendering and Lighthouse/Core Web Vitals still require a real local browser test; no scores are claimed here.
