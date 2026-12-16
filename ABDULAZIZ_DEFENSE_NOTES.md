# Abdulaziz Bakhramov — BI & AI Defence Notes

**Role:** BI & AI Lead
**Module ownership:** management dashboard and KPIs, sales/product/inventory analytics, AI demand forecast, forecast validation, analytics figures.
**Full write-up:** [BI_AI_REPORT.md](BI_AI_REPORT.md)

## 1. What I implemented

| Area | Implementation |
|---|---|
| Four management KPIs | `GET /api/bi/dashboard` in `app.py`: total revenue, total orders, average order value, low-stock products. Each KPI has a formula, a decision note and the change vs the previous period |
| Live updates | KPIs are computed from SQLite on every request. The Dashboard polls every 10 s, redraws when `data_version` changes and highlights the changed KPI cards |
| Charts | Sales trend (revenue / orders / AOV), revenue by category, top-10 product performance, inventory pressure by store and a "replenish first" product list. Plain SVG with tooltips and data tables |
| AI forecast | `forecast.py`: weekly category demand from SQLite, then Ridge regression (lags, 4-week average, lag 52, seasonality), then a recursive 4-week forecast with an 80% range |
| Purchasing guidance | `/api/ai/forecast` compares the forecast with live stock, minimum stock, open POs and supplier lead time, then recommends one action: Reorder now, Prepare extra stock, Slow purchasing or Maintain plan |
| Validation | Rolling-origin hold-out on the last 8 weeks for horizons 1–4. Metrics: MAE, RMSE, MAPE, WAPE, bias and interval coverage, compared with naive, 4-week average and seasonal-naive baselines |
| Analysis | `analysis.py`: Q1–Q8 SQL report, KPIs with YoY growth, category/product performance, seasonality index, inventory pressure. Draws `fig_dashboard.png` and `fig_sales_analysis.png` |
| Tests | `test_app.py`: the four KPIs equal independent SQL; an unpaid checkout does not change revenue; after payment, revenue rises by the order total and orders by 1; forecast shape, intervals, horizons and that the model beats naive |

## 2. Exam demo (slot 7:45–9:15 in `DEMO_RUNBOOK.md`, about 1.5 minutes)

Before the defence: start the server about a minute early (the forecast model trains in the background at start-up), sign in as `manager / manager123` in a second browser tab and leave the Dashboard open.

1. **Dashboard** opens on **Report year**: the same four numbers as slide 3, plus the order the customer paid a minute ago in Dastan's step. Point at the revenue and order count.
2. One sentence per KPI: revenue (financial performance), orders (business activity), AOV (pricing and promotions), low-stock products (replenishment priority).
3. Scroll: sales trend (November–December hoodie peak), product performance (three hoodies lead), inventory pressure by store and the "Replenish first" list.
4. Open **AI forecast**:
   * Read the business recommendation.
   * Point out what the chart shows: blue = actual, orange dashed = forecast, shaded band = 80% range.
   * Click **Kids**. In the purchasing plan it is marked "Prepare extra stock". Say that the manager opens Low stock → Create PO for the empty Kids positions, and the AI never orders by itself.
5. Scroll to **Model validation**: the model has the lowest error of all methods at every horizon.

Optional live proof: pay an order in another tab and point at the revenue card changing within 10 seconds.

## 3. Speech text

### Slide 3 (about 50 seconds)

> Good afternoon. I'm Abdulaziz, and I was responsible for business intelligence and AI: turning the data in our shared database into information a manager can act on.
>
> This slide shows the management dashboard. It has four KPIs, and each one is tied to a decision. For the reporting year, December 2025 to November 2026, **total revenue** is 139.1 million tenge, up 10.7 percent. That shows financial performance. **Total orders** are 4,069, up 9.8 percent. That is business activity, and it drives staffing and fulfilment capacity. **Average order value** is 34,188 tenge, almost flat. So growth comes from more customers, not bigger baskets, and that is a signal to test bundles or free-delivery thresholds. Finally, **16 of 20 products** have at least one store size below minimum stock, and 75 positions are empty, so the manager knows what to replenish first.
>
> All numbers are calculated directly from the shared SQLite database, and the dashboard refreshes every ten seconds. A payment made in the shop appears without reloading the page.

### Slide 4 (about 50 seconds)

> Reporting tells us what already happened. Forecasting tells us what is likely to happen, so purchasing can start before demand arrives.
>
> Our model is a Ridge regression trained on 104 weeks of our own order history. It uses the last weeks, the four-week average, the same week last year and the season. For the next four weeks it forecasts 789 units. More importantly, it turns that into a recommendation: prepare extra stock for **Kids, Accessories and Bottoms**, where demand is expected to rise by 10 to 25 percent.
>
> We validated it on eight weeks the model never saw. Its error is **15.9 percent lower** than simply repeating last week, and the typical error is about 18 percent. A forecast is not a guarantee: promotions, weather or competitors can change demand. So it supports the manager's decision, and the manager still approves every purchase order.

### Live demo (about 1.5 minutes)

> I'm signed in as the manager. The dashboard opens on the reporting year, with the same numbers as my slide plus the order our customer just paid: revenue and the order count went up by exactly that order.
>
> Below is the sales trend. The November–December peak is the hoodie season. Product performance shows the three hoodies leading. Inventory pressure shows which stores have the most low and empty positions, and "Replenish first" links to the low-stock screen where purchase orders are created.
>
> Now the AI forecast. At the top is the business recommendation. In the chart, blue is actual demand, the orange dashed line is the forecast, and the band is the 80 percent range. In the purchasing plan, Kids is marked "Prepare extra stock". So the manager goes to Low stock and orders for the empty Kids positions first. The AI never orders automatically. At the bottom is the validation: on hidden weeks the model beats all three simple rules at every horizon.

## 4. Likely questions

| Question | Answer |
|---|---|
| Why does the dashboard show a different number than the slide? | It doesn't on **Report year**: that equals the slide plus orders placed during the demo. **All time** covers the whole history; the rolling 12/90/30-day windows end at the latest order (today), and the synthetic history stops on 30.11.2026, so they include a gap. |
| Where do the KPI numbers come from? | SQL on `Orders` (paid, not cancelled) and `Inventory` in the shared DB, on every request. The same SQL is in `analysis.py`, and `test_app.py` compares them with independent queries. |
| Why paid and not delivered? | Revenue is realised when the customer pays. Delivery is a logistics state. Cancelled orders are excluded, and unpaid checkouts are shown separately as "pending". |
| What exactly is a "low-stock product"? | A product with at least one store size/colour at or below its reorder level (minimum stock). The card also shows the number of low and empty store positions. |
| Why Ridge regression and not a neural network? | Only 104 weeks × 5 categories are available. A regularised linear model doesn't overfit, trains in milliseconds and every weight can be explained. A neural network needs much more data. |
| What are the features? | Lag 1 and lag 2 weeks, 4-week moving average, same week last year, week-of-year sine/cosine, category. The strongest weights are lag 52 and the 4-week average (0.37 each). |
| How did you validate it? | The last 8 complete weeks were hidden from training. From each week the model forecast 1–4 weeks ahead and was compared with three baselines. MAE is 6.1–6.5 units versus 7.1–7.7 for naive. |
| Is 16% better significant? | It's a consistent improvement at all four horizons, and the model has the lowest MAE of all methods. But the test window is short and the model wins on only about 52–60% of individual weeks. I say this openly; more history would make the claim stronger. |
| Why is Outerwear not forecast? | It has no sales history yet. The system says "No forecast" rather than inventing one. |
| Why does the forecast start on 30 November when today is later? | The synthetic history ends on 30.11.2026. Incomplete weeks are excluded, otherwise a one-day week would look like a collapse in demand. With real daily data the forecast always starts from the last complete week. |
| How does it reduce stockouts? | It shows rising categories before demand arrives. The manager orders for empty and low positions first, plans key items toward the upper range and accounts for supplier lead time. |
| Does the AI create purchase orders? | No. It recommends. A human approves in Low stock → Create PO, which keeps accountability with the buyer. |
| What if a promotion is planned? | The model doesn't know about it, so the buyer should adjust the forecast upward. A future version could add a promotion flag as a feature. |

## 5. Cross-learning with Abilkaiyr (Data & ERP)

* My KPIs read his tables: `Orders`, `OrderItems`, `ProductVariants`, `Products`, `Inventory`, `PurchaseOrders`, `Suppliers`.
* His stock movement ledger changes `data_version`, which triggers the dashboard refresh.
* Small exercise for the pair: change a store's stock in **Stock check** as `storeNN`, then show the low-stock KPI and the inventory-pressure chart change on the manager dashboard.
