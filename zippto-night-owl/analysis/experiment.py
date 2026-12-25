"""Free-delivery experiment readout. Unit of randomisation = customer, so every test is customer-level."""
import sys, pathlib
import numpy as np, pandas as pd
from scipy import stats
import statsmodels.formula.api as smf
ROOT = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from run import build
OUT = ROOT / "outputs"

def user_table(con):
    return con.execute("""
    SELECT a.customer_id, a.experiment_group AS grp, c.city,
      date_diff('day', c.signup_date, DATE '2026-09-28') AS tenure_days,
      COUNT(o.order_id) FILTER (WHERE NOT since_launch) AS pre_orders,
      COALESCE(SUM(gmv) FILTER (WHERE NOT since_launch),0) AS pre_gmv,
      COUNT(o.order_id) FILTER (WHERE since_launch AND daypart='night') AS n_orders,
      COALESCE(SUM(gmv) FILTER (WHERE since_launch AND daypart='night'),0) AS n_gmv,
      COALESCE(SUM(cm) FILTER (WHERE since_launch AND daypart='night'),0) AS n_cm,
      COALESCE(SUM(cm+store_cost) FILTER (WHERE since_launch AND daypart='night'),0) AS n_cm_var,
      COUNT(o.order_id) FILTER (WHERE since_launch AND daypart='day') AS d_orders,
      COALESCE(SUM(cm+store_cost) FILTER (WHERE since_launch),0) AS all_cm_var
    FROM assignment a JOIN customers c USING (customer_id)
    LEFT JOIN orders_clean o USING (customer_id)
    GROUP BY ALL""").df()

def mean_diff(u, col):
    t, c = u[u.grp=="free_delivery"][col], u[u.grp=="control"][col]
    d = t.mean()-c.mean(); se = np.sqrt(t.var()/len(t)+c.var()/len(c))
    return dict(control=c.mean(), free=t.mean(), diff=d, lo=d-1.96*se, hi=d+1.96*se,
                lift_pct=100*d/c.mean(), p=2*stats.norm.sf(abs(d/se)))

def ratio_diff(u, num, den):
    """Per-order metric (AOV, margin/order). Delta method, clustered on customer."""
    res = {}
    for g, x in u.groupby("grp"):
        y, n = x[num].to_numpy(float), x[den].to_numpy(float)
        r = y.sum()/n.sum(); res[g] = (r, np.var(y-r*n, ddof=1)/(len(x)*n.mean()**2))
    (c, vc), (t, vt) = res["control"], res["free_delivery"]
    d, se = t-c, np.sqrt(vc+vt)
    return dict(control=c, free=t, diff=d, lo=d-1.96*se, hi=d+1.96*se, lift_pct=100*d/abs(c), p=2*stats.norm.sf(abs(d/se)))

def main(data):
    con = build(data); u = user_table(con)
    u["converted"] = (u.n_orders>0).astype(float)
    u["pre_aov"] = u.pre_gmv/u.pre_orders.replace(0, np.nan)

    # 1. Randomisation checks
    n = u.grp.value_counts()
    bal = [dict(check="Sample ratio (users)", control=n["control"], free=n["free_delivery"], p=stats.chisquare(n.values).pvalue)]
    for col in ["tenure_days","pre_orders","pre_aov"]:
        a, b = u[u.grp=="control"][col].dropna(), u[u.grp=="free_delivery"][col].dropna()
        bal.append(dict(check=col, control=a.mean(), free=b.mean(), p=stats.ttest_ind(a,b,equal_var=False).pvalue,
                        smd=(b.mean()-a.mean())/np.sqrt((a.var()+b.var())/2)))
    ct = pd.crosstab(u.grp, u.city)
    bal.append(dict(check="city mix", p=stats.chi2_contingency(ct).pvalue))
    pd.DataFrame(bal).to_csv(OUT/"exp_balance.csv", index=False)

    # 2. Effects
    rows = {"Conversion (ordered at night at least once)": mean_diff(u,"converted"),
            "Night orders per assigned user": mean_diff(u,"n_orders"),
            "Night orders per night user (not causal)": mean_diff(u[u.converted==1],"n_orders"),
            "Night AOV (INR)": ratio_diff(u,"n_gmv","n_orders"),
            "Night margin per order, store cost in": ratio_diff(u,"n_cm","n_orders"),
            "Night margin per order, before store cost": ratio_diff(u,"n_cm_var","n_orders"),
            "Night margin per assigned user, before store cost": mean_diff(u,"n_cm_var"),
            "Day orders per assigned user": mean_diff(u,"d_orders"),
            "All-day margin per assigned user, before store cost": mean_diff(u,"all_cm_var")}
    pd.DataFrame(rows).T.rename_axis("metric").to_csv(OUT/"exp_effects.csv")

    # CUPED: use pre-launch order count to tighten the frequency estimate
    theta = np.cov(u.n_orders, u.pre_orders)[0,1]/u.pre_orders.var()
    u["n_cuped"] = u.n_orders - theta*(u.pre_orders-u.pre_orders.mean())
    pd.DataFrame([mean_diff(u,"n_cuped")]).to_csv(OUT/"exp_cuped.csv", index=False)

    # 3. Novelty: week by week
    wk = con.execute("""SELECT customer_id, date_diff('day', DATE '2026-09-28', CAST(ts_ist AS DATE))//7+1 AS week, COUNT(*) AS n
        FROM orders_clean WHERE since_launch AND daypart='night' GROUP BY 1,2""").df()
    grid = u[["customer_id","grp"]].merge(pd.DataFrame({"week":range(1,9)}), how="cross").merge(wk, how="left").fillna({"n":0})
    w = []
    for k, x in grid.groupby("week"):
        r = mean_diff(x,"n"); base = r["control"]
        w.append(dict(week=k, control=base, free=r["free"], lift_pct=r["lift_pct"], lo_pct=100*r["lo"]/base, hi_pct=100*r["hi"]/base, p=r["p"]))
    pd.DataFrame(w).to_csv(OUT/"exp_weekly.csv", index=False)
    grid["free"] = (grid.grp=="free_delivery").astype(int)
    m = smf.ols("n ~ free*week", grid).fit(cov_type="cluster", cov_kwds={"groups": pd.factorize(grid.customer_id)[0]})
    late = grid[grid.week>=7].groupby(["customer_id","grp"], as_index=False).n.sum()
    pd.DataFrame([dict(test="free x week slope (orders/user/week)", est=m.params["free:week"],
                       lo=m.conf_int().loc["free:week",0], hi=m.conf_int().loc["free:week",1], p=m.pvalues["free:week"]),
                  dict(test="weeks 7-8 difference (orders/user, 2 weeks)", **{k:v for k,v in zip(["est","lo","hi","p"],
                       [mean_diff(late,"n")[z] for z in ["diff","lo","hi","p"]])})]).to_csv(OUT/"exp_novelty_test.csv", index=False)
    for f in ["exp_balance","exp_effects","exp_cuped","exp_weekly","exp_novelty_test"]:
        print(f"\n== {f}\n", pd.read_csv(OUT/f"{f}.csv").to_string(index=False))

if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv)>1 else ROOT/"data")
