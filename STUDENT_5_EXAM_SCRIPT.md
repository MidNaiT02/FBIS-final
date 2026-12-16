# Student 5 exam speech and Q&A
**Shointay Aigerim — CRM & Business Analysis Lead**

## Slide 5 — CRM and business analysis (about 45–60 seconds)

My name is Aigerim Shointay. I lead CRM and business analysis. Our system addresses stock discrepancies, slow order processing and weak customer retention. The ERP, order workflow and CRM connect these problems to one database.

CRM has three segments: New with zero delivered orders, Regular with one or two, and VIP with three or more. VIP customers automatically receive ten percent off using LOYAL10. Profiles track spending, order history and purchase frequency. Only eligible accounts can receive the offer.

Compared with LC Waikiki and Zara's public shopping features, our proposed advantage is one connected system for inventory, order history, forecasting and explainable loyalty pricing. We propose a one-store, twelve-month pilot with staff training and a full estimated budget of 5.95 million tenge, including development. These are planning estimates, not actual company expenses.

## Additional business details for questions (not extra slides)

- Company: Qazaq Republic is a Kazakh everyday-apparel brand founded in 2017. The prototype's operating data are synthetic.
- Competitive comparison: LC Waikiki and Zara. See COMPETITOR_ANALYSIS.md for all five criteria; public sites do not establish their internal systems or tier rules. Qazaq Republic already has QR+ cashback.
- Pilot: months 1–2 requirements, 3–4 ERP, 5–6 e-commerce and CRM, 7–8 supply chain, 9–10 BI and AI, 11 staff training/testing, 12 deployment/evaluation.
- Estimate: 4,800,000 KZT development plus 1,150,000 KZT non-development envelope = 5,950,000 KZT. The detailed breakdown is in IMPLEMENTATION_PLAN.md and the slide notes.

## CRM demonstration

Use STUDENT_5_DEMO.md. Say: "New means no delivered orders, Regular means one or two, VIP means three or more. Repeat buyers have at least two deliveries. Valuable customers are in the top ten percent of positive spending profiles, including ties. These two flags support analysis rather than changing loyalty eligibility."

After opening the example profiles: "Customer 1520 has a cancelled order. It is part of history but does not count. The two orders for Customer 003 total 29,700 tenge. Customer 009 has three delivered orders worth 140,100 tenge and qualifies. Recent frequency may be zero because the recorded purchases are historical."

At checkout: "The customer session identifies the purchasing account, not the delivery recipient. Two 9,900 tenge units cost 19,800. The backend calculates the automatic 10% discount of 1,980, so the final total is 17,820. Typing the same code cannot add a second discount. A New or Regular buyer receives an error for LOYAL10. The order stores the code and discount and the simulated payment uses the stored total."

## Possible questions

**Why is one delivered order Regular?** It is explicitly required by the assignment. The base team's rule classified one delivery as New; we corrected the shared calculation and use the same logic for all screens.

**Does a pending or paid order count?** No. Only the delivered status qualifies. Cancelled orders stay visible for traceability.

**Does a return remove VIP status?** A return reason does not currently change delivered status or store a refund amount for item returns. A financial loyalty policy would need a refund-aware rule.

**Can a customer use another person's VIP phone?** The customer account ID comes from authenticated login. The recipient's phone cannot determine eligibility. Staff-assisted orders verify normalized phone and name; actual identity checks remain necessary before a real launch.

**How is promotion history stored?** The existing Promotions table determines the active offer. Orders stores discount_amount, promo_code and total, and the price is recalculated during the existing stock-reservation transaction. Payments uses the saved total; the order history shows the original price and final price for discounted orders.

**How did you protect teammates' work?** I retained their database, inventory ledger, multi-item cart, payments, supplier/PO workflows, status event history, UI design, BI and AI modules. I integrated CRM in their existing endpoints and screens and updated the tests and business slides.

**Why do the budget amounts differ?** The one-store team envelope excludes paid software work. The full hypothetical estimate adds it. Neither is a real company cost.
