# BI & AI report: management dashboard and demand forecast

**Owner:** Bakhramov Abdulaziz, BI & AI Lead
**Code:** `app.py` (`GET /api/bi/dashboard`, `GET /api/ai/forecast`), `forecast.py`, `analysis.py`, `static/index.html` (Dashboard and AI forecast screens)
**Figures:** `figures/fig_dashboard.png`, `figures/fig_forecast.png`, `figures/fig_sales_analysis.png`
**Data outputs:** `data/bi_analysis.json`, `data/forecast.json`, `data/forecast_horizons.json`, `data/forecast_next4.csv`, `data/forecast_test_results.csv`

> All sales, stock and customer records are synthetic. The numbers below demonstrate the calculations and are not Qazaq Republic's real results. Figures are from the shipped database. The live dashboard changes as soon as new transactions are made.

---

## A. Business Intelligence dashboard

### A.1 Four KPIs and the decision each supports

The dashboard reads the shared SQLite database on every request. A **completed sale** is an order with `payment_status = 'paid'` and `status != 'cancelled'`. The same definition is used in `app.py` and `analysis.py`, so the dashboard and this report always agree.

| KPI | Formula (SQL) | Last 12 months (01.12.2025–30.11.2026) | vs previous 12 months | Business decision it supports |
|---|---|---:|---:|---|
| **Total revenue** | `SUM(Orders.total)` for completed sales (after discounts) | **139.1 M KZT** | +10.7% | **Evaluate financial performance.** Compare with plan and with last year; if revenue falls behind, review assortment, prices and marketing spend. |
| **Total orders** | `COUNT(*)` of completed orders | **4,069** | +9.8% | **Evaluate business activity.** Order volume drives staffing in stores, packing capacity for online orders and the marketing reach needed. |
| **Average order value (AOV)** | Total revenue ÷ total orders | **34,188 KZT** | +0.9% | **Improve pricing and promotions.** AOV is almost flat while orders grow, so growth comes from more customers, not bigger baskets. Bundles (hoodie + joggers), free-delivery thresholds or cross-selling can raise it. A discount that lowers AOV needs a matching rise in volume. |
| **Low-stock products** | Products with ≥ 1 store size/colour where `stock_qty ≤ reorder_level` | **16 of 20** products (402 store positions low, 75 empty) | current state | **Prioritise replenishment.** Create purchase orders first for the products with the most empty positions (Hoodie Zip, T-shirt Print A, T-shirt Oversize), using the supplier and suggested quantity in **Low stock → Create PO**. |

All-time values (whole history in the database): revenue 264.7 M KZT, 7,775 completed orders, AOV 34,049 KZT.

### A.2 What the dashboard shows

| Block | Content | Management use |
|---|---|---|
| KPI cards | The four KPIs, change vs the previous equal period, formula and decision note | Weekly performance check |
| Period filter | **Report year** (default: from 01.12.2025 to the latest order, the same figures as the presentation plus any new order) / All time / 12 months / 90 days / 30 days (rolling windows ending at the latest order) | Compare short-term and long-term performance |
| Sales trend | Monthly (all, 12 months) or weekly (90 or 30 days) revenue, orders or AOV, with tooltips (revenue, orders, AOV, online revenue) | Seasonality, effect of promotions |
| Revenue by category | Share of line revenue per category | Buying budget and shelf-space allocation |
| Product performance | Top 10 products by revenue, coloured by category. The full ranking is in the data table | Which products deserve stock priority, and which need promotion or range review |
| Inventory pressure | Low and empty stock positions per store (status colours plus labels) and a "replenish first" product list | Where to send stock and what to order first |
| ERP and operational KPIs | Live paid sales, pending checkout value, units on hand, online share, fulfilment time, return rate, repeat rate | Operational follow-up |

Every chart has hover tooltips and a **Show data table** view, so no information depends on colour alone.

### A.3 How values update when transactions change

* `GET /api/bi/dashboard` runs the KPI SQL on each request. Nothing is pre-computed.
* The Dashboard screen polls the API every 10 seconds. If the `data_version` (latest order ID, paid/cancelled counts, latest stock movement) or any KPI value changes, it redraws the BI section and highlights the KPI cards that changed.
* `test_app.py` proves it. An unpaid checkout does **not** change revenue. After the test payment, revenue rises by exactly the order total and orders by 1. The four KPI values are also checked against independent SQL.

---

## B. AI demand forecasting

### B.1 Historical sales dataset

* Source tables: `Orders` → `OrderItems` → `ProductVariants` → `Products` (category).
* Demand = units in non-cancelled orders, grouped by **ISO week (Monday start)** and **category**.
* 104 complete weeks, from 02.12.2024 to 29.11.2026, for 5 categories: Accessories, Bottoms, Hoodie, Kids and T-shirt. Outerwear was added to the catalogue later and has no sales history, so it is shown as "no forecast" rather than guessed.
* Weekly averages: T-shirt 50, Hoodie 42, Bottoms 24, Kids 20, Accessories 14 units.
* Data preparation (`forecast.load_weekly_demand`):
  * Weeks with no sales are filled with 0.
  * A partial first week is dropped, and so is the current (unfinished) week.
  * Trailing weeks below 25% of the recent median are treated as a data gap and excluded. The synthetic history ends on 30.11.2026, so the one-day week starting that day would otherwise look like a sales collapse.

### B.2 Model

| Item | Choice | Why |
|---|---|---|
| Algorithm | Ridge regression (scikit-learn, α = 1) | Small dataset, so a regularised linear model is stable and explainable |
| Features | lag 1 week, lag 2 weeks, 4-week moving average, same week last year (lag 52), week-of-year sine/cosine, category | Captures momentum, recent level and yearly seasonality |
| Scaling | Each category is divided by its own average | One pooled model learns from all categories, including small ones |
| Forecast | Recursive: week +1 is predicted, then fed back as the lag for week +2, and so on up to +4 | The same procedure is used in validation and in production |
| Uncertainty | 80% interval = forecast ± 1.28 × standard deviation of hold-out errors for that horizon | Gives managers a planning range, not one number |
| Retraining | Automatic. The API retrains when the demand data change (cached otherwise) | Forecast stays current with new orders |

Learned weights on the scaled inputs: lag 52 = 0.37 and 4-week average = 0.37 are the strongest, followed by lag 1 = 0.15. Demand is mainly driven by **recent level + same season last year**.

### B.3 Next four weeks (from the shipped database)

| Category | Week of 30.11 | 07.12 | 14.12 | 21.12 | 4 weeks | Last 4 weeks | Trend |
|---|---:|---:|---:|---:|---:|---:|---:|
| Accessories | 22 | 21 | 19 | 19 | 81 | 68 | +19.1% |
| Bottoms | 29 | 28 | 25 | 27 | 109 | 99 | +10.1% |
| Hoodie | 79 | 80 | 74 | 78 | 311 | 338 | −8.0% |
| Kids | 29 | 33 | 28 | 36 | 126 | 101 | +24.8% |
| T-shirt | 36 | 43 | 42 | 41 | 162 | 149 | +8.7% |
| **Total** | **195** (166–224) | **205** (178–232) | **188** (160–216) | **201** (176–226) | **789** | 755 | +4.5% |

Values in brackets are the 80% range. See `data/forecast_next4.csv` and `figures/fig_forecast.png`.

**Business recommendation shown in the app:** prepare additional inventory for **Kids (+24.8%), Accessories (+19.1%) and Bottoms (+10.1%)** before the expected increase in demand, starting with their low and empty store positions. Hoodies stay at the winter peak level (~78 units a week), so keep the current hoodie plan and refill only the 129 low hoodie positions.

### B.4 Purchasing plan logic

For each category the API combines the forecast with **live** stock (`Inventory`), minimum stock (`reorder_level`), open purchase orders and supplier lead time:

| Action | Rule |
|---|---|
| Reorder now | High-scenario demand (sum of 4-week upper bounds) > stock above minimum + open purchase orders. The suggested quantity is the gap |
| Prepare extra stock | Forecast ≥ 10% above the last 4 weeks |
| Slow purchasing | Forecast ≥ 10% below the last 4 weeks |
| Maintain plan | Otherwise. Replenish only the low store positions |

The system **does not create purchase orders automatically**. The manager confirms them in Low stock → Create PO, which is Alibek's purchasing process.

### B.5 Validation

The last **8 complete weeks** (05.10.2026–29.11.2026) were hidden from training. From every week in that window, the model forecast 1–4 weeks ahead. Its errors were compared with three simple rules a planner could use without AI.

| Horizon | Model MAE | Naive MAE (repeat last week) | 4-week average MAE | Same week last year MAE | Model WAPE | 80% range coverage |
|---|---:|---:|---:|---:|---:|---:|
| 1 week | **6.13** | 7.12 | 6.44 | 7.38 | 17.8% | 85.0% |
| 2 weeks | **6.25** | 7.60 | 6.38 | 7.23 | 18.1% | 85.7% |
| 3 weeks | **6.50** | 7.40 | 7.40 | 7.13 | 18.6% | 83.3% |
| 4 weeks | **6.14** | 7.72 | 7.29 | 6.84 | 16.5% | 84.0% |

* **MAE** is the mean absolute error in units per category-week. **WAPE** is total absolute error divided by total actual units.
* Over horizons 1–4 the model's MAE is **15.9% lower than the naive rule** (13.9% at 1 week ahead).
* It has the lowest MAE of all four methods at every horizon.
* Bias is about −1.3 units: the model slightly under-forecasts, which matters for peaks. Managers should plan key items toward the upper end of the range.
* Honest limits:
  * The model beats naive on only about 52–60% of individual points. The gain is in average error, not every week.
  * The test window is short: 8 weeks × 5 categories.
  * Interval coverage is measured on the same hold-out used to size the interval, so it is optimistic.
  * More history and promotion data would be needed before relying on it in production.

Validation is re-run by `python forecast.py` and by the API each time it retrains.

---

## C. AI and business decisions

**What data does the model use?**
Only the company's own order history from the shared database: units sold per category per week. It does not use customer personal data. From that history it builds:

* last week and the week before,
* the 4-week average,
* the same week last year,
* the season of the year.

**Why is AI useful for a retailer?**
Clothing demand is strongly seasonal (`figures/fig_sales_analysis.png`):

* hoodies peak in November–December at about 2× an average month and drop to about 0.3× in July;
* T-shirts peak in June–July;
* kids' items peak in August (back to school).

A model learns these patterns for every category at once and updates every week. Doing that by hand in a spreadsheet takes time and depends on one person's judgement.

**How is forecasting different from ordinary reporting?**

| Reporting (BI dashboard) | Forecasting (AI) |
|---|---|
| Looks back: what was sold | Looks ahead: what is likely to be sold |
| Exact numbers from transactions | Estimates with an uncertainty range |
| Answers "how did we perform?" | Answers "how much should we buy and where?" |
| Triggers a reaction after the problem appears (an empty shelf) | Lets the company act before the problem appears |

**How can predictions reduce stock shortages?**
The manager compares the 4-week forecast with stock on hand and supplier lead time. When a category is expected to rise (Kids +25%), purchase orders go out before demand arrives:

1. Start with the store positions that are already empty or below minimum.
2. Stock key sizes toward the upper end of the 80% range.
3. Place the purchase order early enough that the supplier lead time is covered.

Fewer empty shelves means fewer lost sales and fewer customers going to a competitor. Forecasting falling demand (slow purchasing) also prevents tying money up in excess stock.

**Why are predictions not guaranteed results?**

* The model only knows the past. Promotions, weather, a competitor's sale, a viral product or a new collection can change demand in ways history does not show.
* The 80% range means about 1 week in 5 is expected to fall outside it.
* The data in this project are synthetic. On real data the model must be re-validated.

The forecast is **decision support**. A buyer reviews it weekly, adds market knowledge and approves every purchase order.

---

## D. Data analysis summary

| Analysis | Key finding (12 months to 30.11.2026) | Where |
|---|---|---|
| Sales trend | Revenue grew 10.7% year on year. December and November are the strongest months (16.0 M and 15.8 M KZT) | `fig_dashboard.png`, Dashboard → Sales trend |
| AOV | AOV moves with the season: about 26–30 K KZT in summer (T-shirts) and about 40 K in winter (hoodies). Annual AOV is flat (+0.9%) | `fig_sales_analysis.png` |
| Category performance | Hoodie 46.6% of revenue, T-shirt 20.9%, Bottoms 18.0% (fastest growing, +16.2%), Kids 11.1% (+14.0%), Accessories 3.4% | `data/bi_analysis.json`, Dashboard → Revenue by category |
| Product performance | Top 3 products (Hoodie Heavy, Hoodie Zip, Hoodie Basic) = 36.7% of revenue | Dashboard → Product performance |
| Seasonality | Peak month: Hoodie in November, T-shirt and Bottoms in June, Kids in August, Accessories in December | `fig_sales_analysis.png` |
| Inventory pressure | 16 of 20 products have low positions. Stores 03 and 01 are the most pressured (41 and 40 low positions). Store 05 has the most empty positions (10) | Dashboard → Inventory pressure |
| Forecast validation | 15.9% lower error than the naive rule over 1–4 weeks, WAPE about 18% | Section B.5, AI forecast → Model validation |

### Reproduce

```bash
python analysis.py     # KPIs, SQL report, bi_analysis.json, fig_dashboard.png, fig_sales_analysis.png
python forecast.py     # weekly data, validation, next-4-week forecast, fig_forecast.png
python test_app.py     # includes BI live-update and forecast checks
```
