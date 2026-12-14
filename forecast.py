import sqlite3, json, os, numpy as np, pandas as pd
os.makedirs("figures", exist_ok=True)
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from sklearn.linear_model import Ridge
con = sqlite3.connect("data/qazaq_republic.db")
df = pd.read_sql_query("""SELECT o.created_at, oi.quantity, p.category FROM OrderItems oi JOIN Orders o ON o.order_id=oi.order_id
 JOIN ProductVariants v ON v.variant_id=oi.variant_id JOIN Products p ON p.product_id=v.product_id WHERE o.status='delivered'""", con, parse_dates=["created_at"])
df["week"] = df.created_at.dt.to_period("W-SUN").dt.start_time
wk = df.pivot_table(index="week", columns="category", values="quantity", aggfunc="sum", fill_value=0).sort_index()
wk = wk.iloc[1:-1] if len(wk)>104 else wk   # drop partial edge weeks
cats = list(wk.columns); N = len(wk)
rows = []
for c in cats:
    s = wk[c].astype(float)
    mean = s.iloc[:N-8].mean()
    for t in range(52, N):
        woy = wk.index[t].isocalendar().week
        rows.append(dict(cat=c, t=t, y=s.iloc[t], lag1=s.iloc[t-1], lag2=s.iloc[t-2], ma4=s.iloc[t-4:t].mean(), lag52=s.iloc[t-52],
                         sin=np.sin(2*np.pi*woy/52), cos=np.cos(2*np.pi*woy/52), scale=mean))
d = pd.DataFrame(rows)
feat = ["lag1","lag2","ma4","lag52","sin","cos"]
X = d[feat].div(d.scale, axis=0); X = pd.concat([X, pd.get_dummies(d.cat).astype(float)], axis=1)
y = d.y / d.scale
test = d.t >= N-8
m = Ridge(alpha=1.0).fit(X[~test], y[~test])
d["pred"] = m.predict(X) * d.scale
te = d[test]
mae_model = float((te.y-te.pred).abs().mean()); mae_naive = float((te.y-te.lag1).abs().mean()); mae_ma4 = float((te.y-te.ma4).abs().mean())
mape_model = float(100*((te.y-te.pred).abs()/te.y.clip(lower=1)).mean()); mape_naive = float(100*((te.y-te.lag1).abs()/te.y.clip(lower=1)).mean())
out = dict(weeks=int(N), train_weeks=int(N-8-52), test_weeks=8, mae_model=round(mae_model,2), mae_naive=round(mae_naive,2), mae_ma4=round(mae_ma4,2),
           mape_model=round(mape_model,1), mape_naive=round(mape_naive,1), improvement=round(100*(mae_naive-mae_model)/mae_naive,1),
           improvement_ma4=round(100*(mae_ma4-mae_model)/mae_ma4,1), period=f"{wk.index[0].date()} to {wk.index[-1].date()}")
print(out); json.dump(out, open("data/forecast.json","w"), indent=1)
te.to_csv("data/forecast_test_results.csv", index=False); wk.to_csv("data/weekly_units_by_category.csv")
# chart: Hoodie and T-shirt (clear seasonality) + total
fig, axs = plt.subplots(1, 2, figsize=(9.2, 3.0), sharey=False)
for ax, c in zip(axs, ["Hoodie", "T-shirt"]):
    s = wk[c]; tt = d[(d.cat==c)&test]
    ax.plot(wk.index[N-30:], s.iloc[N-30:], color="#1F3864", lw=1.6, label="Actual")
    ax.plot(wk.index[tt.t], tt.pred, color="#C0504D", lw=2, marker="o", ms=3.5, label="Model forecast")
    ax.plot(wk.index[tt.t], tt.lag1, color="#7F7F7F", lw=1.2, ls="--", label="Naive (last week)")
    ax.axvline(wk.index[N-8], color="#999", lw=0.8, ls=":")
    ax.set_title(f"{c}: weekly units", fontsize=10); ax.tick_params(labelsize=8); ax.grid(alpha=.25)
    for l in ax.get_xticklabels(): l.set_rotation(30)
axs[0].legend(fontsize=8, loc="upper left"); fig.tight_layout(); fig.savefig("figures/fig_forecast.png", dpi=200); print("ok")

# ---- Multi-week horizon check (h = 1, 4, 8 weeks ahead), same last-8-week test window, same model family ----
def run_h(h):
    r = []
    for c in cats:
        s = wk[c].astype(float); mean = s.iloc[:N-8].mean()
        for t in range(52+h, N):
            woy = wk.index[t].isocalendar().week
            r.append(dict(cat=c, t=t, y=s.iloc[t], base=s.iloc[t-h], ma4=s.iloc[t-h-3:t-h+1].mean(), lag52=s.iloc[t-52],
                          sin=np.sin(2*np.pi*woy/52), cos=np.cos(2*np.pi*woy/52), scale=mean))
    dd = pd.DataFrame(r)
    F = ["base","ma4","lag52","sin","cos"]
    XX = dd[F].div(dd.scale, axis=0); XX = pd.concat([XX, pd.get_dummies(dd.cat).astype(float)], axis=1)
    yy = dd.y/dd.scale; tst = dd.t >= N-8
    mm = Ridge(alpha=1.0).fit(XX[~tst], yy[~tst]); dd["pred"] = mm.predict(XX)*dd.scale; e = dd[tst]
    ae_m = (e.y-e.pred).abs(); ae_n = (e.y-e.base).abs(); ae_s = (e.y-e.lag52).abs()
    return dict(horizon_weeks=h, n_test_points=int(len(e)), train_rows=int((~tst).sum()), mae_model=round(float(ae_m.mean()),2), mae_naive=round(float(ae_n.mean()),2),
                mae_seasonal_naive=round(float(ae_s.mean()),2), improvement_vs_naive=round(100*float(ae_n.mean()-ae_m.mean())/float(ae_n.mean()),1),
                model_better_share=round(100*float((ae_m<ae_n).mean()),1))
hz = [run_h(h) for h in (1, 4, 8)]
for x in hz: print(x)
json.dump(hz, open("data/forecast_horizons.json","w"), indent=1)
