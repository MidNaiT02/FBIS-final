"""Recalculate the illustrative business case with explicit, editable assumptions.
Run from the project root: python business_case.py
All input sales data are simulated; margin, recovery, labour and cost assumptions
must be validated with Qazaq Republic before being presented as actual forecasts.
"""
import json
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DB = ROOT / "data" / "qazaq_republic.db"
OUT = ROOT / "data"
P0, P1 = "2025-12-01", "2026-12-01"

# The previous business-case file encodes these project-cost assumptions in its
# net_y1/net_y2 arithmetic. They are surfaced here and flagged for confirmation.
old = json.loads((OUT / "bizcase.json").read_text())
old_base = old["base"]
implementation_cost = int(round(old_base["benefit"] - old_base["net_y1"]))
annual_operating_cost = int(round(old_base["benefit"] - old_base["net_y2"]))

# The previous model's 12-month time-saving estimate is retained as an assumption.
hours_saved_per_month = 12
hourly_staff_cost_kzt = 1650
annual_labour_saving = hours_saved_per_month * hourly_staff_cost_kzt * 12
# Legacy estimate in the original file (KZT 245,583) was labelled as lost sales,
# but the data cannot validate stockout-driven lost demand; preserve it only as an
# explicitly excluded reference, never as part of the calculated benefit.
UNVALIDATED_STOCKOUT_LOST_REVENUE_ESTIMATE = 245583

# Conservative scenario: only half of gross cancelled-order line value is assumed
# to be recovered. The DB total is zeroed for cancelled orders, so use line values.
recovery_rate = 0.50
contribution_margin = 0.30  # illustrative only; replace with company-confirmed margin

con = sqlite3.connect(DB)
try:
    cancelled_gross, cancelled_n = con.execute(f"""
        SELECT COALESCE(SUM(oi.quantity * oi.unit_price), 0), COUNT(DISTINCT o.order_id)
        FROM Orders o JOIN OrderItems oi ON oi.order_id = o.order_id
        WHERE o.status='cancelled' AND o.channel='online' AND o.created_at >= ? AND o.created_at < ?
    """, (P0, P1)).fetchone()
    online_orders = con.execute(f"""
        SELECT COUNT(*) FROM Orders
        WHERE channel='online' AND created_at >= ? AND created_at < ?
    """, (P0, P1)).fetchone()[0]
finally:
    con.close()

recovered_cancelled_sales = cancelled_gross * recovery_rate
incremental_contribution = recovered_cancelled_sales * contribution_margin
annual_benefit = annual_labour_saving + incremental_contribution
per_order = annual_benefit / online_orders if online_orders else 0
net_y1 = annual_benefit - implementation_cost
net_y2 = annual_benefit - annual_operating_cost
cumulative_y2 = net_y1 + net_y2
if net_y1 >= 0:
    payback_months = implementation_cost / annual_benefit * 12 if annual_benefit > 0 else None
elif net_y2 > 0:
    payback_months = 12 + (-net_y1 / net_y2) * 12
else:
    payback_months = None

base = {
    "annual_labour_saving_kzt": round(annual_labour_saving),
    "gross_cancelled_order_line_value_kzt": int(cancelled_gross),
    "cancelled_online_orders": int(cancelled_n),
    "assumed_cancellation_recovery_rate": recovery_rate,
    "recovered_cancelled_sales_revenue_kzt": round(recovered_cancelled_sales),
    "assumed_contribution_margin": contribution_margin,
    "contribution_profit_from_recovered_sales_kzt": round(incremental_contribution),
    "unsupported_stockout_lost_sales_estimate_excluded_kzt": UNVALIDATED_STOCKOUT_LOST_REVENUE_ESTIMATE,
    "annual_benefit_kzt": round(annual_benefit),
    "online_orders_in_period": int(online_orders),
    "benefit_per_online_order_kzt": round(per_order, 2),
    "implementation_cost_kzt": implementation_cost,
    "annual_operating_cost_from_year_2_kzt": annual_operating_cost,
    "net_cash_flow_year_1_kzt": round(net_y1),
    "net_cash_flow_year_2_kzt": round(net_y2),
    "cumulative_net_cash_flow_end_year_2_kzt": round(cumulative_y2),
    "payback_months_including_year_2_operating_cost": round(payback_months, 1) if payback_months is not None else None,
    "break_even_equivalent_orders_excluding_recurring_cost": round(implementation_cost / per_order) if per_order else None,
    # Backward-compatible keys used by any existing report templates.
    "time": round(annual_labour_saving),
    "canc": round(recovered_cancelled_sales),
    "lost": 0,
    "benefit": round(annual_benefit),
    "per_order": round(per_order),
    "net_y1": round(net_y1),
    "net_y2": round(net_y2),
    "payback": round(payback_months, 1) if payback_months is not None else None,
    "breakeven": round(implementation_cost / per_order) if per_order else None,
}

# Multi-variable sensitivity: hours saved per month, cancellation recovery,
# contribution margin. Values are scenarios, not claims about actual company KPIs.
sensitivity = {}
for hours in (6, 12, 18):
    for recovery in (0.25, 0.50, 0.75):
        for margin in (0.20, 0.30, 0.40):
            labour = hours * hourly_staff_cost_kzt * 12
            recovered_sales = cancelled_gross * recovery
            contribution = recovered_sales * margin
            benefit = labour + contribution
            y1 = benefit - implementation_cost
            y2 = benefit - annual_operating_cost
            if y1 >= 0:
                pb = implementation_cost / benefit * 12 if benefit > 0 else None
            elif y2 > 0:
                pb = 12 + (-y1 / y2) * 12
            else:
                pb = None
            key = f"{hours}h_{int(recovery*100)}pct_{int(margin*100)}margin"
            sensitivity[key] = {
                "hours_saved_per_month": hours,
                "cancellation_recovery_rate": recovery,
                "contribution_margin": margin,
                "labour_saving_kzt": round(labour),
                "gross_recovered_sales_kzt": round(recovered_sales),
                "contribution_profit_kzt": round(contribution),
                "annual_benefit_kzt": round(benefit),
                "net_year_1_kzt": round(y1),
                "net_year_2_kzt": round(y2),
                "cumulative_net_end_year_2_kzt": round(y1+y2),
                "payback_months": round(pb, 1) if pb is not None else None,
            }

result = {
    "period": {"from": P0, "to_exclusive": P1},
    "data_status": "SIMULATED PROJECT DATA — not actual Qazaq Republic financial records",
    "base": base,
    "assumptions": {
        "hours_saved_per_month": hours_saved_per_month,
        "hourly_staff_cost_kzt": hourly_staff_cost_kzt,
        "cancellation_recovery_rate": recovery_rate,
        "contribution_margin": contribution_margin,
        "implementation_cost_kzt": implementation_cost,
        "annual_operating_cost_from_year_2_kzt": annual_operating_cost,
        "assumption_validation": "Confirm labour hours/rate, contribution margin, recovery rate, implementation cost and annual operating cost with Qazaq Republic. Project costs were inferred from the previous bizcase.json arithmetic, not independently evidenced.",
        "excluded_items": "The previous stockout/lost-sales estimate is excluded because the dataset does not identify the monetary value of demand lost to stockouts. Do not add it until supported by evidence.",
    },
}
(OUT / "bizcase.json").write_text(json.dumps(result, indent=2) + "\n")
(OUT / "bizcase_sensitivity.json").write_text(json.dumps(sensitivity, indent=2) + "\n")
summary = f"""# Business Case — revised calculation

**Status:** illustrative scenario based on the project's simulated dataset, not verified company financial data.

| Metric | Value |
|---|---:|
| Cancelled online orders in period | {base['cancelled_online_orders']:,} |
| Gross value of cancelled order-item lines | {base['gross_cancelled_order_line_value_kzt']:,} KZT |
| Assumed recovered share of cancelled sales | {base['assumed_cancellation_recovery_rate']:.0%} |
| Estimated recovered sales revenue | {base['recovered_cancelled_sales_revenue_kzt']:,} KZT |
| Assumed contribution margin | {base['assumed_contribution_margin']:.0%} |
| Contribution profit from recovered sales | {base['contribution_profit_from_recovered_sales_kzt']:,} KZT |
| Assumed annual labour saving | {base['annual_labour_saving_kzt']:,} KZT |
| **Estimated annual benefit** | **{base['annual_benefit_kzt']:,} KZT** |
| One-time implementation cost (inferred) | {base['implementation_cost_kzt']:,} KZT |
| Annual operating cost from Year 2 (inferred) | {base['annual_operating_cost_from_year_2_kzt']:,} KZT |
| Net cash flow — Year 1 | {base['net_cash_flow_year_1_kzt']:,} KZT |
| Net cash flow — Year 2 | {base['net_cash_flow_year_2_kzt']:,} KZT |
| Cumulative net cash flow at end of Year 2 | {base['cumulative_net_cash_flow_end_year_2_kzt']:,} KZT |
| **Estimated payback period** | **{base['payback_months_including_year_2_operating_cost']:.1f} months** |

## Calculation method

Recovered sales are not treated as profit. The estimated contribution profit is calculated as recovered cancelled-order revenue multiplied by an assumed contribution margin. Annual labour savings are added separately as an assumed cost saving.

The previous stockout/lost-sales estimate ({base['unsupported_stockout_lost_sales_estimate_excluded_kzt']:,} KZT) is excluded from the benefit because the dataset does not measure monetary demand lost to stockouts.

## Assumptions that must be confirmed

- 50% of the gross cancelled-order line value can be recovered.
- Contribution margin is 30%; use the actual company margin instead.
- Staff time savings are 12 hours per month at 1,650 KZT per hour.
- Implementation cost of 946,000 KZT and annual operating cost of 180,000 KZT are inferred from the earlier Business Case arithmetic, not supported by separate cost quotations.
- All sales and operational records in this project are simulated. Obtain Qazaq Republic evidence before presenting this as a forecast.

See `data/bizcase_sensitivity.json` for sensitivity scenarios across labour hours saved, recovery rate and contribution margin.
"""
(ROOT / "BUSINESS_CASE_SUMMARY.md").write_text(summary)
print(json.dumps(base, indent=2))
