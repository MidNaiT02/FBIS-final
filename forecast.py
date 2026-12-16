"""AI demand forecasting for Qazaq Republic (owner: Bakhramov Abdulaziz, BI & AI lead).

One module is used by both the web application (``GET /api/ai/forecast``) and this
command-line script, so the numbers shown in the dashboard and in the report come
from exactly the same data preparation, model and validation code.

Pipeline
--------
1. ``load_weekly_demand``  - units sold per product category per ISO week, read
   directly from the shared SQLite database (all non-cancelled orders).
2. ``make_features``       - lag 1, lag 2, 4-week moving average, same week last
   year (lag 52) and a sine/cosine week-of-year seasonal signal. Values are divided
   by each category's average so one pooled model can learn from all categories.
3. ``Ridge`` regression    - a regularised linear model (scikit-learn).
4. ``backtest``            - hold out the last 8 weeks, forecast 1-4 weeks ahead from
   every origin and compare with naive, moving-average and seasonal baselines.
5. ``forecast_next``       - retrain on all weeks and forecast the next four weeks
   recursively, with an 80% interval derived from the back-test errors.

Run ``python forecast.py`` to refresh data/forecast.json, data/forecast_horizons.json,
data/forecast_next4.csv, data/weekly_units_by_category.csv and figures/fig_forecast.png.
All data in this project is synthetic.
"""
from __future__ import annotations

import json
import os
import sqlite3
from dataclasses import dataclass
from datetime import date, datetime, timedelta

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge

BASE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_DB = os.environ.get("QR_DB", os.path.join(BASE, "data", "qazaq_republic.db"))

FEATURES = ["lag1", "lag2", "ma4", "lag52", "sin", "cos"]
HORIZON = 4            # weeks forecast for the manager
TEST_WEEKS = 8         # hold-out window used for validation
MIN_WEEKS = 60         # 52 weeks for the seasonal lag + a few training rows
RIDGE_ALPHA = 1.0
Z80 = 1.2816           # two-sided 80% normal interval
GAP_RATIO = 0.25       # a trailing week below 25% of the recent median is treated as not yet loaded


# --------------------------------------------------------------------------- data
def _connect(con_or_path):
    if isinstance(con_or_path, sqlite3.Connection):
        return con_or_path, False
    return sqlite3.connect(con_or_path or DEFAULT_DB), True


def load_weekly_demand(con_or_path=None, as_of: date | None = None):
    """Return (weekly DataFrame, info dict).

    Rows are Monday week-starts, columns are product categories, values are units
    ordered in non-cancelled orders. Only complete weeks are kept: the first week is
    dropped if history starts mid-week, the current week is dropped, and trailing
    weeks with abnormally low volume (a data gap, e.g. the synthetic history ending
    before today) are excluded and reported in ``info``.
    """
    con, close = _connect(con_or_path)
    try:
        raw = pd.read_sql_query(
            """SELECT o.created_at, oi.quantity, p.category
               FROM OrderItems oi JOIN Orders o ON o.order_id = oi.order_id
               JOIN ProductVariants v ON v.variant_id = oi.variant_id
               JOIN Products p ON p.product_id = v.product_id
               WHERE o.status != 'cancelled'""", con, parse_dates=["created_at"])
    finally:
        if close:
            con.close()
    info = dict(excluded_recent_weeks=[], first_order=None, last_order=None)
    if raw.empty:
        return pd.DataFrame(), info
    info["first_order"] = str(raw.created_at.min())
    info["last_order"] = str(raw.created_at.max())
    raw["week"] = raw.created_at.dt.to_period("W-SUN").dt.start_time
    wk = raw.pivot_table(index="week", columns="category", values="quantity", aggfunc="sum", fill_value=0)
    full_index = pd.date_range(wk.index.min(), wk.index.max(), freq="7D")
    wk = wk.reindex(full_index, fill_value=0).sort_index().astype(float)
    wk.index.name = "week"

    # First week: drop if the history starts after that Monday (partial week).
    if raw.created_at.min().normalize() > wk.index[0]:
        wk = wk.iloc[1:]
    # Current/incomplete weeks: a week is complete once its Sunday has passed.
    as_of = as_of or max(date.today(), raw.created_at.max().date() + timedelta(days=1))
    wk = wk[[(w + timedelta(days=7)).date() <= as_of for w in wk.index]]
    # Trailing data gap: e.g. history ends on a Monday and the demo runs weeks later.
    while len(wk) > 12:
        total = wk.sum(axis=1)
        if total.iloc[-1] >= GAP_RATIO * total.iloc[-13:-1].median():
            break
        info["excluded_recent_weeks"].append(str(wk.index[-1].date()))
        wk = wk.iloc[:-1]
    return wk, info


# ----------------------------------------------------------------------- features
def _woy(ts) -> int:
    return int(pd.Timestamp(ts).isocalendar().week)


def _feature_row(hist: np.ndarray, week_start, scale: float) -> dict:
    """Features to predict the week that starts at ``week_start`` from ``hist`` (all earlier weeks)."""
    w = _woy(week_start)
    return dict(lag1=hist[-1] / scale, lag2=hist[-2] / scale, ma4=hist[-4:].mean() / scale,
                lag52=hist[-52] / scale, sin=np.sin(2 * np.pi * w / 52), cos=np.cos(2 * np.pi * w / 52))


def make_features(wk: pd.DataFrame, scales: dict) -> pd.DataFrame:
    rows = []
    for cat in wk.columns:
        s = wk[cat].to_numpy(float)
        for t in range(52, len(wk)):
            r = _feature_row(s[:t], wk.index[t], scales[cat])
            r.update(cat=cat, t=t, week=wk.index[t], y=s[t], y_scaled=s[t] / scales[cat])
            rows.append(r)
    return pd.DataFrame(rows)


def _design(df: pd.DataFrame, cats: list) -> np.ndarray:
    dummies = np.stack([(df.cat == c).to_numpy(float) for c in cats], axis=1)
    return np.hstack([df[FEATURES].to_numpy(float), dummies])


@dataclass
class DemandModel:
    model: Ridge
    cats: list
    scales: dict

    def predict_one(self, cat: str, hist: np.ndarray, week_start) -> float:
        row = pd.DataFrame([{**_feature_row(hist, week_start, self.scales[cat]), "cat": cat}])
        return max(0.0, float(self.model.predict(_design(row, self.cats))[0]) * self.scales[cat])

    def recursive(self, cat: str, hist: np.ndarray, first_week, steps: int) -> list:
        """Forecast ``steps`` weeks; each prediction is fed back as the next week's lag."""
        h, out = list(hist), []
        for k in range(steps):
            p = self.predict_one(cat, np.asarray(h), first_week + timedelta(days=7 * k))
            out.append(p)
            h.append(p)
        return out


def fit(wk: pd.DataFrame, upto: int | None = None) -> DemandModel:
    """Train on weeks with index < ``upto`` (all weeks by default)."""
    upto = len(wk) if upto is None else upto
    cats = list(wk.columns)
    scales = {c: max(float(wk[c].iloc[:upto].mean()), 1.0) for c in cats}
    feats = make_features(wk.iloc[:upto], scales)
    model = Ridge(alpha=RIDGE_ALPHA).fit(_design(feats, cats), feats.y_scaled)
    return DemandModel(model, cats, scales)


# --------------------------------------------------------------------- validation
def _metrics(y, p) -> dict:
    y, p = np.asarray(y, float), np.asarray(p, float)
    err = y - p
    return dict(mae=round(float(np.abs(err).mean()), 2),
                rmse=round(float(np.sqrt((err ** 2).mean())), 2),
                mape=round(float(100 * (np.abs(err) / np.clip(y, 1, None)).mean()), 1),
                wape=round(float(100 * np.abs(err).sum() / max(y.sum(), 1)), 1),
                bias=round(float((p - y).mean()), 2))


def backtest(wk: pd.DataFrame, test_weeks: int = TEST_WEEKS, horizon: int = HORIZON):
    """Rolling-origin back-test on the last ``test_weeks`` weeks.

    The model is trained once on the weeks before the test window (it never sees the
    answers). From every origin inside the window it forecasts 1..horizon weeks ahead
    recursively, exactly as in production. Baselines use only information available
    at the origin.
    """
    n = len(wk)
    start = n - test_weeks
    dm = fit(wk, upto=start)
    rows = []
    for cat in wk.columns:
        s = wk[cat].to_numpy(float)
        for origin in range(start, n):            # first forecast week = origin
            preds = dm.recursive(cat, s[:origin], wk.index[origin], horizon)
            for h, p in enumerate(preds, start=1):
                t = origin + h - 1
                if t >= n:
                    break
                rows.append(dict(cat=cat, week=wk.index[t].date(), horizon=h, actual=s[t], model=round(p, 2),
                                 naive=s[origin - 1], ma4=s[origin - 4:origin].mean(), seasonal_naive=s[t - 52],
                                 scale=dm.scales[cat]))
    bt = pd.DataFrame(rows)
    by_h = []
    for h, g in bt.groupby("horizon"):
        m = _metrics(g.actual, g.model)
        rel = (g.actual - g.model) / g.scale
        by_h.append(dict(horizon_weeks=int(h), n_test_points=int(len(g)), **{f"{k}_model": v for k, v in m.items()},
                         mae_naive=_metrics(g.actual, g.naive)["mae"], mae_ma4=_metrics(g.actual, g.ma4)["mae"],
                         mae_seasonal_naive=_metrics(g.actual, g.seasonal_naive)["mae"],
                         model_better_than_naive_pct=round(100 * float(((g.actual - g.model).abs() < (g.actual - g.naive).abs()).mean()), 1),
                         rel_error_std=round(float(rel.std(ddof=1)), 4),
                         interval80_coverage_pct=None))
    # Interval calibration check: share of actuals inside the 80% band built from rel_error_std.
    std_h = {r["horizon_weeks"]: r["rel_error_std"] for r in by_h}
    inside = ((bt.actual - bt.model).abs() <= Z80 * bt.horizon.map(std_h) * bt.scale)
    for r in by_h:
        r["interval80_coverage_pct"] = round(100 * float(inside[bt.horizon == r["horizon_weeks"]].mean()), 1)
    by_h = [{**r, "improvement_vs_naive_pct": round(100 * (r["mae_naive"] - r["mae_model"]) / r["mae_naive"], 1)} for r in by_h]
    return bt, by_h


def summary_metrics(wk: pd.DataFrame, bt: pd.DataFrame, by_h: list) -> dict:
    """Headline validation numbers (1-week-ahead), keys kept compatible with earlier versions."""
    one = bt[bt.horizon == 1]
    four = bt[bt.horizon <= HORIZON]
    m1, n1, a1, s1 = (_metrics(one.actual, one[c]) for c in ("model", "naive", "ma4", "seasonal_naive"))
    m4, n4 = _metrics(four.actual, four.model), _metrics(four.actual, four.naive)
    return dict(
        weeks=int(len(wk)), train_weeks=int(len(wk) - TEST_WEEKS - 52), test_weeks=TEST_WEEKS,
        period=f"{wk.index[0].date()} to {wk.index[-1].date()}",
        mae_model=m1["mae"], mae_naive=n1["mae"], mae_ma4=a1["mae"], mae_seasonal_naive=s1["mae"],
        rmse_model=m1["rmse"], mape_model=m1["mape"], mape_naive=n1["mape"], wape_model=m1["wape"], bias_model=m1["bias"],
        improvement=round(100 * (n1["mae"] - m1["mae"]) / n1["mae"], 1),
        improvement_ma4=round(100 * (a1["mae"] - m1["mae"]) / a1["mae"], 1),
        mae_model_h1_4=m4["mae"], mae_naive_h1_4=n4["mae"], wape_model_h1_4=m4["wape"],
        improvement_h1_4=round(100 * (n4["mae"] - m4["mae"]) / n4["mae"], 1),
        interval80_coverage_pct=round(float(np.mean([r["interval80_coverage_pct"] for r in by_h])), 1),
        definition="Hold-out = last 8 complete weeks, never used for training. MAE = mean absolute error in units per "
                   "category-week; WAPE = total absolute error / total actual units; naive = last observed week repeated.")


# ----------------------------------------------------------------------- forecast
def forecast_next(wk: pd.DataFrame, by_h: list, horizon: int = HORIZON):
    """Retrain on every complete week and forecast the next ``horizon`` weeks."""
    dm = fit(wk)
    std_h = {r["horizon_weeks"]: r["rel_error_std"] for r in by_h}
    first = wk.index[-1] + timedelta(days=7)
    rows = []
    for cat in wk.columns:
        s = wk[cat].to_numpy(float)
        for h, p in enumerate(dm.recursive(cat, s, first, horizon), start=1):
            half = Z80 * std_h.get(h, std_h[max(std_h)]) * dm.scales[cat]
            week = first + timedelta(days=7 * (h - 1))
            rows.append(dict(category=cat, horizon_week=h, week_start=str(week.date()),
                             forecast_units=int(round(p)), lower80=int(max(0, round(p - half))), upper80=int(round(p + half)),
                             same_week_last_year=int(s[len(s) - 52 + h - 1])))
    return rows, dm


def total_forecast(rows: list) -> list:
    """All-category totals; the 80% band combines category half-widths in quadrature (errors partly cancel)."""
    out = []
    for h in sorted({r["horizon_week"] for r in rows}):
        g = [r for r in rows if r["horizon_week"] == h]
        point = sum(r["forecast_units"] for r in g)
        half = float(np.sqrt(sum(((r["upper80"] - r["lower80"]) / 2) ** 2 for r in g)))
        out.append(dict(horizon_week=h, week_start=g[0]["week_start"], forecast_units=point,
                        lower80=int(max(0, round(point - half))), upper80=int(round(point + half)),
                        same_week_last_year=sum(r["same_week_last_year"] for r in g)))
    return out


def run(con_or_path=None, as_of: date | None = None, prepared=None) -> dict:
    """Full pipeline: data -> back-test -> next-4-week forecast. Used by the API and the CLI.

    ``prepared`` may be the (weekly, info) pair from load_weekly_demand, so a caller can close
    its database connection before the slower training step.
    """
    wk, info = prepared if prepared is not None else load_weekly_demand(con_or_path, as_of)
    if len(wk) < MIN_WEEKS:
        raise ValueError(f"At least {MIN_WEEKS} complete weeks of demand history are required (found {len(wk)}).")
    bt, by_h = backtest(wk)
    rows, dm = forecast_next(wk, by_h)
    coef = dict(zip(FEATURES + [f"category={c}" for c in dm.cats], [round(float(x), 3) for x in dm.model.coef_]))
    history = [dict(week_start=str(w.date()), **{c: int(wk.loc[w, c]) for c in wk.columns}) for w in wk.index[-26:]]
    return dict(weekly=wk, info=info, backtest=bt, horizons=by_h, metrics=summary_metrics(wk, bt, by_h),
                forecast=rows, total=total_forecast(rows), history=history, coefficients=coef, categories=list(wk.columns),
                data_through=str((wk.index[-1] + timedelta(days=6)).date()))


# ---------------------------------------------------------------------------- CLI
def _plot(res: dict, path: str):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    wk, bt, fc = res["weekly"], res["backtest"], pd.DataFrame(res["forecast"])
    cats = list(wk.columns)
    total_hist = wk.sum(axis=1).iloc[-30:]
    fc_total = pd.DataFrame(res["total"]).set_index("week_start")
    fc_total.index = pd.to_datetime(fc_total.index)
    # Start the forecast line at the last actual week so the eye can follow the continuation.
    bridge_x = [total_hist.index[-1]] + list(fc_total.index)
    bridge_y = [total_hist.iloc[-1]] + list(fc_total.forecast_units)
    one = bt[bt.horizon == 1].groupby("week")[["actual", "model", "naive"]].sum()
    one.index = pd.to_datetime(one.index)

    INK, MODEL, NAIVE = "#1F3864", "#C0504D", "#7F7F7F"
    fig = plt.figure(figsize=(10.5, 6.4))
    gs = fig.add_gridspec(2, 3, hspace=0.55, wspace=0.32)
    ax = fig.add_subplot(gs[0, :])
    ax.plot(total_hist.index, total_hist.values, color=INK, lw=1.8, label="Actual weekly units (all categories)")
    ax.plot(one.index, one.model, color=MODEL, lw=1.6, marker="o", ms=3, label="Back-test: model, 1 week ahead")
    ax.plot(one.index, one.naive, color=NAIVE, lw=1.1, ls="--", label="Back-test: naive (last week)")
    ax.fill_between(fc_total.index, fc_total.lower80, fc_total.upper80, color=MODEL, alpha=0.15, lw=0)
    ax.plot(bridge_x, bridge_y, color=MODEL, lw=2.2, marker="s", ms=4, markevery=list(range(1, len(bridge_x))),
            label="Next 4 weeks forecast (80% band)")
    ax.axvline(one.index.min(), color="#999", lw=0.8, ls=":")
    ax.text(one.index.min(), ax.get_ylim()[1] * 0.97, " hold-out", fontsize=7, color="#666", va="top")
    ax.axvline(fc_total.index.min(), color="#999", lw=0.8, ls=":")
    ax.set_title("AI demand forecast - total weekly units (simulated data)", fontsize=10, color=INK, weight="bold")
    ax.grid(alpha=0.25); ax.tick_params(labelsize=7.5); ax.legend(fontsize=7, loc="upper left", ncol=2)
    ax.set_ylabel("units / week", fontsize=8)
    for i, c in enumerate(["Hoodie", "T-shirt", "Bottoms"] if {"Hoodie", "T-shirt", "Bottoms"} <= set(cats) else cats[:3]):
        a = fig.add_subplot(gs[1, i])
        s = wk[c].iloc[-20:]
        f = fc[fc.category == c]
        fx = pd.to_datetime(f.week_start)
        a.plot(s.index, s.values, color=INK, lw=1.5)
        a.fill_between(fx, f.lower80, f.upper80, color=MODEL, alpha=0.15, lw=0)
        a.plot([s.index[-1]] + list(fx), [s.iloc[-1]] + list(f.forecast_units), color=MODEL, lw=2, marker="s", ms=3,
               markevery=list(range(1, len(fx) + 1)))
        a.set_title(f"{c}: weekly units", fontsize=9); a.grid(alpha=0.25); a.tick_params(labelsize=7)
        for lbl in a.get_xticklabels():
            lbl.set_rotation(30)
    m = res["metrics"]
    fig.text(0.5, 0.005, f"Hold-out validation (last {m['test_weeks']} weeks): MAE model {m['mae_model']} vs naive {m['mae_naive']} units "
             f"per category-week ({m['improvement']}% better); 1-4 week WAPE {m['wape_model_h1_4']}%; "
             f"80% band covered {m['interval80_coverage_pct']}% of actuals.", ha="center", fontsize=7.5, color="#333")
    fig.savefig(path, dpi=200, bbox_inches="tight")
    plt.close(fig)


def main():
    os.chdir(BASE)
    os.makedirs("figures", exist_ok=True)
    res = run(DEFAULT_DB)
    m = res["metrics"]
    print("Weekly demand:", m["period"], f"({m['weeks']} weeks, categories: {', '.join(res['categories'])})")
    if res["info"]["excluded_recent_weeks"]:
        print("Excluded incomplete trailing weeks:", res["info"]["excluded_recent_weeks"])
    print(json.dumps(m, indent=1))
    for r in res["horizons"]:
        print(f"h={r['horizon_weeks']}: MAE {r['mae_model']} (naive {r['mae_naive']}, seasonal {r['mae_seasonal_naive']}), "
              f"WAPE {r['wape_model']}%, better than naive in {r['model_better_than_naive_pct']}% of points, "
              f"80% band coverage {r['interval80_coverage_pct']}%")
    print(pd.DataFrame(res["forecast"]).pivot(index="category", columns="week_start", values="forecast_units"))
    print("Total:", [(t["week_start"], t["forecast_units"], f'{t["lower80"]}-{t["upper80"]}') for t in res["total"]])
    json.dump(m, open("data/forecast.json", "w"), indent=1)
    json.dump(res["horizons"], open("data/forecast_horizons.json", "w"), indent=1)
    res["backtest"].to_csv("data/forecast_test_results.csv", index=False)
    res["weekly"].to_csv("data/weekly_units_by_category.csv")
    pd.DataFrame(res["forecast"]).to_csv("data/forecast_next4.csv", index=False)
    _plot(res, "figures/fig_forecast.png")
    print("Saved data/forecast*.json, data/forecast_next4.csv and figures/fig_forecast.png")


if __name__ == "__main__":
    main()
