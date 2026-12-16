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

1. Sign in as `manager / manager123`. The **Dashboard** opens.
2. **Four KPIs** (period "All time"; the customer's order from the earlier demo step is already included):
   * Total revenue: "this is how we evaluate financial performance".
   * Total orders: "business activity: staffing and fulfilment capacity".
   * AOV: "pricing and promotions: it is flat year on year, so growth comes from more customers, not bigger baskets; bundles can raise it".
   * Low-stock products 16 of 20: "replenishment priority".
3. Optional live proof: click **12 months** to show the change-vs-previous-year arrows. If time allows, pay an order in another tab and point at the revenue card flashing within 10 s.
4. Hover the **Sales trend** (November–December peak) and point at **Inventory pressure**: Stores 03 and 01, and the "Replenish first" list.
5. Open **AI forecast**:
   * Read the **business recommendation** banner.
   * Click **Hoodie** in the chart and show the winter level and the 80% range.
   * In the **purchasing plan**, show Kids "Prepare extra stock (+24.8%)".
   * Say: "the manager confirms purchase orders in Low stock → Create PO; the AI does not buy automatically".
6. Scroll to **Model validation**: "on 8 hidden weeks the model's error is 15.9% lower than repeating last week, WAPE about 18%, and it's the best of four methods at every horizon".

## 3. Short defence speech (about 60 seconds)

> "I own the analytical side of the system. The management dashboard calculates four KPIs directly from the shared SQLite database. **Total revenue** and **total orders** show financial performance and business activity. **Average order value** guides pricing and promotions; ours is flat, so growth comes from more customers. **Low-stock products** tells the manager what to replenish first. The values refresh every ten seconds, so a payment made in the shop appears on the dashboard without reloading.
>
> Reporting tells us what already happened. The AI forecast tells us what is likely to happen next. A Ridge regression model learns from two years of weekly sales per category, using the last weeks, the 4-week average and the same week last year, and predicts the next four weeks with an 80% range. It compares that with live stock and recommends an action per category. Right now it says: prepare more Kids, Accessories and Bottoms stock. I validated it on eight hidden weeks: its error is about 16% lower than the simple 'same as last week' rule. It is decision support, not a guarantee; the manager still approves every purchase order."

## 4. Likely questions

| Question | Answer |
|---|---|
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
