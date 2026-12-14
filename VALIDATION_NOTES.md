# Submission validation notes

## Requirements cross-check

- The exam brief requires one connected system with a shared database and 20+ records in each main table. The startup migration now ensures at least 20 products and 20 suppliers; the existing customer, order and inventory tables contain substantially more.
- Required areas are represented in the prototype: ERP/core data, order process, supply chain, CRM, customer e-commerce, three core user roles, BI dashboard and one AI feature.
- Customer, operator, store staff and manager views are separate. Customer orders require simulated payment before fulfilment.
- The three-slide presentation, README and one-page team contribution list are included in this package.

## Items requiring instructor/company confirmation

- **Team size:** the supplied exam brief states teams of 3–4, while this project is allocated to five students. Retain explicit instructor approval before submission.
- **Company evidence:** the operational dataset is synthetic and cannot prove Qazaq Republic's real business problems. Validate the three stated issues with an employee interview or internal company evidence.
- **Competitor comparison:** comparisons use public descriptions of Kaspi and Wildberries seller capabilities; validate any claims before the oral defence if the instructor expects primary research.
- **Financial case:** implementation and operating costs, staff savings, cancellation recovery and contribution margin are assumptions, not supplier quotations or verified company figures.
- **Production security:** staff demo credentials are hard-coded. Payment, courier, email/SMS and marketplace integrations are not live. The application requires deployment hardening before any real customer use.

## Test status

Run `python test_app.py` from the project root. The test creates a temporary database copy and checks the integrated customer-to-store-to-manager flow, CRM, replenishment, AI forecast, KPI permissions, audit log and backup.
