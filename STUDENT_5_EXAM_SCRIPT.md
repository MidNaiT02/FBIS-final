# Student 5 exam speech and Q&A
**Shointay Aigerim — CRM & Business Analysis Lead**

## Slide 1 — Company and business problems

Good afternoon. My name is Aigerim Shointay, and my responsibility is customer relationship management and business analysis.

Qazaq Republic is a Kazakh everyday-apparel brand that started in 2017. Our teaching prototype models a network of twelve stores in eight cities with twenty products. The data are simulated. Our three business risks would need confirmation using real company evidence.

First, stock discrepancies can cause a retailer to accept orders for unavailable sizes. Our ERP checks stock by store and variant, reserves the complete cart, records movements, and recommends replenishment. Second, slow processing and unclear responsibilities can delay an order. Our customer portal, payment state and fulfilment history connect the customer, store and manager. Third, weak retention and generic offers may fail to recognise loyal customers. My CRM tracks delivered purchases, frequency and spending. It automatically offers eligible VIP customers ten percent off.

## Slide 2 — Competitors and competitive advantage

We chose two direct apparel competitors in Kazakhstan: LC Waikiki and Zara. Their official pages describe online shopping, availability information, order support and promotional communication. Qazaq Republic already offers QR+ cashback. Our LOYAL10 proposal is a separate loyalty experiment.

The proposed advantage is that our own retail workflow connects customer orders, store stock, supplier purchase orders, customer history and the demand forecast. Employees can see why a customer qualifies and explain the exact final price. We do not claim that competing retailers lack similar internal systems. Our pilot must validate the advantage.

## Slide 3 — Implementation plan and costs

We propose a twelve-month one-store pilot. First we confirm business requirements and reconcile the database and ERP. In months five and six we introduce the customer shop and CRM. Months seven and eight integrate supply chain. In months nine and ten we check BI and the four-week demand forecast. Month eleven is training and testing, followed by deployment and evaluation in month twelve.

Our team estimates one million one hundred fifty thousand tenge excluding paid development. To include hypothetical paid software work, I added six hundred hours at eight thousand tenge per hour. The full estimated first-year pilot is five million nine hundred fifty thousand tenge. All amounts are planning estimates, not actual Qazaq Republic spending. We need a validated margin and pilot results before calculating ROI.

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
