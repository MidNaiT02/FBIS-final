# Submission validation notes

## Requirements cross-check

- The prototype uses one FastAPI application and one shared SQLite database for customer orders, store inventory, supply chain, CRM, BI and forecasting.
- The startup migration ensures the catalogue includes at least 20 products and 20 suppliers. The customer, order and inventory tables also satisfy the project row minimums.
- Required areas are represented: ERP/core data, order fulfilment, supply chain, CRM, customer e-commerce, role-based views, BI dashboard and AI-assisted demand forecasting.
- Abilkaiyr's database/ERP deliverables include a documented ERD, transactional stock updates, live ERP sales totals, an append-only stock movement ledger and a database validator.
- The five-person contribution split is documented in TEAM_CONTRIBUTIONS.md.

## Important scope and evidence limits

- **Company evidence:** the operational dataset and headline KPIs are synthetic. They demonstrate calculations and workflows, not Qazaq Republic's real performance. Obtain company interview evidence or internal records before presenting the figures as actual business facts.
- **Competitors:** direct apparel competitors are compared using public customer-facing pages for LC Waikiki, Zara and Befree. Kaspi and Wildberries are treated as marketplace channels, not apparel brands. Public sources do not establish competitors' internal ERP architecture.
- **Financial case:** the 1.15M KZT / one-store pilot budget is an illustrative planning envelope and excludes paid development labour and VAT. It is not a quote. No ROI or payback period is claimed without company-confirmed inputs.
- **AI:** the forecast is recalculated from delivered order lines in SQLite. Its four-week error is compared with a seasonal-naive baseline; do not present Ridge as better when its measured MAE is higher.
- **Production security:** staff demo credentials remain hard-coded for classroom use, and sessions are stored in memory. Payment, courier, email/SMS and marketplace integrations are not live. Production deployment requires a hashed staff-account store, persistent session management, CSRF protection, HTTPS, rate limiting, secret management, monitoring and a security review.

## Test status

The repository includes an automated GitHub Actions regression workflow. Read its actual run result before claiming tests passed. Run the following locally before the defence:

```bash
python -m unittest tests.test_frontend -v
python test_app.py
python validate_database.py
```

The integration test uses a temporary database copy. The validator checks row minimums, SQLite integrity, foreign keys, domain anomalies, payment-ledger consistency, order totals and inventory-ledger reconciliation. Browser rendering and Lighthouse/Core Web Vitals still require real browser testing; no scores are claimed here.
