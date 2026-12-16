"""Write a transparent one-store pilot budget; deliberately do not calculate ROI.

All values are planning assumptions for an academic prototype, not quotations or
verified company costs. A financial return needs company-confirmed benefit inputs.
Run from the project root: python business_case.py
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "data"
OUT.mkdir(parents=True, exist_ok=True)

SCOPE = "12-month technical pilot in one selected store"
BUDGET = [
    {"category": "Cloud hosting and database backups (12 months)", "amount_kzt": 360_000},
    {"category": "Domain, TLS and monitoring", "amount_kzt": 90_000},
    {"category": "One-store device and barcode setup", "amount_kzt": 220_000},
    {"category": "Data preparation, migration and UAT", "amount_kzt": 180_000},
    {"category": "Staff training and change support", "amount_kzt": 150_000},
    {"category": "Contingency", "amount_kzt": 150_000},
]
YEAR_2_RECURRING = 450_000
TOTAL = sum(item["amount_kzt"] for item in BUDGET)

result = {
    "data_status": "ILLUSTRATIVE PLANNING ASSUMPTIONS — not vendor quotations or company-approved costs",
    "scope": SCOPE,
    "currency": "KZT",
    "pilot_budget": BUDGET,
    "pilot_budget_total_kzt": TOTAL,
    "year_2_recurring_allowance_kzt": YEAR_2_RECURRING,
    "included": [
        "Cloud hosting and database backups",
        "Domain, TLS and monitoring",
        "One-store barcode/device setup",
        "Data preparation, migration and UAT",
        "Staff training and change support",
        "Contingency",
    ],
    "excluded": [
        "Paid software-development labour",
        "VAT",
        "Major hardware replacement",
        "Full production security/compliance programme",
        "12-store production deployment and enterprise integrations",
    ],
    "roi": {
        "calculated": False,
        "reason": "Company-confirmed gross margin, time saved, cancellation recovery, implementation effort and operating costs are unavailable. No payback period is claimed.",
    },
}
(OUT / "bizcase.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
(OUT / "bizcase_sensitivity.json").write_text(json.dumps({
    "status": "not_calculated",
    "reason": "Sensitivity analysis is intentionally withheld until company-confirmed benefit and cost inputs are available.",
}, indent=2) + "\n", encoding="utf-8")

summary = f"""# Business Case — pilot budget and evidence limits

**Scope:** {SCOPE.lower()}. The demonstration dataset models a 12-store network, but this cost envelope is not a quote for a production rollout across all 12 stores.

## Illustrative one-store pilot budget

| Cost area | Planning assumption |
|---|---:|
""" + "".join(f"| {item['category']} | {item['amount_kzt']:,} KZT |\n" for item in BUDGET) + f"""| **Illustrative pilot envelope** | **{TOTAL:,} KZT** |

Year-2 hosting, backup, domain and monitoring allowance: **{YEAR_2_RECURRING:,} KZT per year**.

These are planning assumptions, not supplier quotations. They assume the application is built by the student team and exclude paid software-development labour, VAT, major hardware replacement and a full production security/compliance programme. Obtain vendor quotations and company IT requirements before treating this as an approved budget.

## What the synthetic dataset can show

The database can calculate order volume, cancelled-order line value, stock levels, fulfilment timestamps, customer repeat behaviour and product demand. These demonstrate how the system reports operational information; they are not verified Qazaq Republic results.

Cancelled-order item-line value is not automatically recoverable revenue or profit. A valid return calculation also requires company-confirmed gross margin, staff time saved, cancellation-recovery rate, implementation effort and operating cost.

## ROI and payback

**No ROI or payback period is claimed.** A defensible return calculation should be prepared only after the company validates the baseline data and the pilot measures actual changes against that baseline.
"""
(ROOT / "BUSINESS_CASE_SUMMARY.md").write_text(summary, encoding="utf-8")
print(json.dumps(result, indent=2))
