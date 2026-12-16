# Qazaq Republic business analysis
**Shointay Aigerim, Student 5 — CRM & Business Analysis Lead**

## Company and business decision

Qazaq Republic is a Kazakh everyday-apparel brand founded in 2017, with online and physical retail channels. Its public FAQ also describes the existing QR+ cashback programme. The university system demonstrates a shared retail operating workflow. Its 12-store, 8-city network, catalogue of 20 products and simulated orders are teaching data. They are not actual company performance or verified evidence of problems with its current internal systems.

## Business problems and system response

| Problem to validate | Current integrated prototype | Expected benefit and pilot evidence |
|---|---|---|
| Inefficient inventory and stock management | Shared ERP inventory by store, size and colour; checkout reserves all lines at a suitable single store, preferring the delivery city; inventory movements record the quantities; low-stock and reorder suggestions lead to supplier purchase orders and goods receipt. | Improved availability and fewer stock-related cancellations. Compare sampled physical and system stock, stock-related cancellation reasons and stockout rate. |
| Slow order processing and limited operational visibility | Customer catalogue, cart, simulated payment and assigned-store tracking; paid orders progress from new to packed, shipped and delivered; lifecycle events, stock and BI dashboard share SQLite. | More reliable hand-offs. Measure median dispatch time and overdue orders, then investigate delays using the event history. |
| Weak retention and limited personalized promotions | CRM aggregates lifetime spending and delivery frequency, identifies repeat/valuable buyers and calculates New, Regular and VIP. LOYAL10 offers eligible VIP profiles 10% off at checkout, with the discount saved on the order. | Test whether consistent targeted service increases repeat purchase and contribution after discounts and fulfilment costs. Use comparable pilot and non-pilot buyers over a full 90-day observation window. |

The team dashboard also tracks online share, processing time, stockouts and returns. Those metrics have a selected reporting window; CRM segments use lifetime deliveries, while CRM frequency uses a recent rolling window. Avoid comparing different populations directly.

## CRM definitions and baseline

| Segment | Delivered orders | Customers in supplied database |
|---|---:|---:|
| New | 0 | 1,296 |
| Regular | 1–2 | 5,946 |
| VIP | 3+ | 258 |
| Total | | 7,500 |

- **Spending:** sum the final totals of delivered orders exactly once per order; these totals already reflect discounts. The base 7,775 delivered orders sum to 264,732,900 KZT. Returns record reasons without refund values; CRM spending is neither profit nor net cash after refunds.
- **Frequency:** number of deliveries over the last 365 calendar days including today, using the server date. Last purchase uses the latest delivered timestamp, falling back to creation date where missing.
- **Repeat buyers:** at least two lifetime deliveries, 1,232 in the baseline. This overlaps Regular and VIP.
- **Valuable buyers:** top 10% of positive lifetime-spend profiles, round rank up and include ties. In this pilot assumption, the baseline cutoff is 84,600 KZT and 624 profiles qualify. This does not change the VIP rule and is not a claim about profitability.
- **Eligibility:** only delivered orders count. Pending, paid but not delivered, and cancelled orders remain in history without qualifying. A return reason does not change an order's delivered status; confirm a refund-aware policy with the retailer before adoption.

## Integrated promotion and customer identity

The customer portal uses the logged-in account's customer ID, independent of delivery recipient, name and phone. Staff match the supplied phone digits and normalized profile name; mismatches or duplicate phone records are refused. This is a consistency check, not independent identity verification. The server quotes catalogue prices and active promotion eligibility, then recalculates within the existing atomic stock reservation transaction. It uses the team's Promotions table and immutable order total, promo_code and discount_amount fields. Simulated payment charges that locked order total. One eligible code applies once to the full basket; an explicit ineligible or unknown code is rejected. No real QR+ integration is claimed.

## Pilot recommendation

Start with one store and online orders, agree stock accuracy, dispatch and repeat-rate baselines, evaluate contribution after discounts and refunds, and avoid a rollout decision until a complete retention observation window exists. The pilot budget and assumptions are in IMPLEMENTATION_PLAN.md and the original team's BUSINESS_CASE_SUMMARY.md. No ROI or payback is claimed.

## Sources

- [Qazaq Republic, About](https://qazaqrepublic.com/ru/about) and [FAQ](https://qazaqrepublic.com/ru/faq), checked 16 December 2026.
- Current team prototype, app.py, crm.py, data/qazaq_republic.db, DATABASE_DESIGN.md, BI_AI_REPORT.md and BUSINESS_CASE_SUMMARY.md.
