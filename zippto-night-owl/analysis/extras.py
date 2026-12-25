"""Margin tables, decision scenarios, habit check, day-order spillover and 4-week forecast."""
import sys, pathlib
import numpy as np, pandas as pd
ROOT = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from run import build
OUT = ROOT / "outputs"
BAND = """CASE WHEN hr<4 THEN '00-04' WHEN hr<6 THEN '04-06' WHEN hr<12 THEN '06-12'
          WHEN hr<18 THEN '12-18' WHEN hr<22 THEN '18-22' ELSE '22-24' END"""

def main(data):
    con = build(data); q = lambda s: con.execute(s).df()
    def save(df, name):
        df.to_csv(OUT/f"{name}.csv", index=False); print(f"\n== {name}\n{df.round(3).to_string(index=False)}")

    cols = """COUNT(*) AS orders, AVG(gmv) AS gmv, AVG(discount) AS discount, AVG(net_revenue) AS net_revenue,
      AVG(rider_cost) AS rider, AVG(packaging_cost) AS packaging, AVG(store_cost) AS night_store,
      AVG(cm) AS cm, AVG(cm - refund) AS cm_after_full_refunds"""
    save(q(f"SELECT {BAND} AS hour_band, {cols} FROM orders_clean WHERE since_launch GROUP BY 1 ORDER BY 1"), "margin_by_band")
    save(q(f"SELECT city, {BAND} AS hour_band, {cols} FROM orders_clean WHERE since_launch GROUP BY 1,2 ORDER BY 1,2"), "margin_by_city_band")

    # Run-rate scenarios from the last two weeks (after the launch buzz), per week.
    # "Fee restored" = control behaviour scaled to every assigned user.
    s = q("""
      WITH u AS (SELECT COUNT(*) AS all_u, COUNT(*) FILTER (WHERE experiment_group='control') AS ctl_u FROM assignment),
      w AS (SELECT * FROM orders_clean WHERE daypart='night' AND ts_ist >= TIMESTAMP '2026-11-09')
      SELECT city,
        COUNT(*)/2.0 AS actual_orders_wk, SUM(cm+store_cost)/2.0 AS actual_var_cm_wk,
        COUNT(*) FILTER (WHERE experiment_group='control')/2.0 * ANY_VALUE(all_u)/ANY_VALUE(ctl_u) AS fee_orders_wk,
        SUM(cm+store_cost) FILTER (WHERE experiment_group='control') /
          COUNT(*) FILTER (WHERE experiment_group='control') AS fee_var_cm_order
      FROM w, u GROUP BY city ORDER BY city""")
    store_wk = 4*7*2300.0
    s["store_cost_wk"] = store_wk
    s["actual_net_wk"] = s.actual_var_cm_wk - store_wk
    s["fee_restored_net_wk"] = s.fee_orders_wk*s.fee_var_cm_order - store_wk
    s["breakeven_orders_wk"] = store_wk/s.fee_var_cm_order
    s["two_store_net_wk"] = s.fee_orders_wk*s.fee_var_cm_order - store_wk/2
    s["two_store_demand_needed_pct"] = 100*(store_wk/2)/(s.fee_orders_wk*s.fee_var_cm_order)
    save(s, "scenarios_weekly")

    # Habit: do early night users keep coming back?
    save(q("""WITH n AS (SELECT customer_id, experiment_group AS grp, date_diff('day', DATE '2026-09-28', CAST(ts_ist AS DATE))//7+1 AS wk
                 FROM orders_clean WHERE daypart='night' AND since_launch),
        first AS (SELECT customer_id, grp, MIN(wk) AS f FROM n GROUP BY 1,2)
        SELECT grp, COUNT(*) AS early_night_users,
          100.0*AVG((EXISTS(SELECT 1 FROM n WHERE n.customer_id=first.customer_id AND wk IN (3,4)))::INT) AS active_wk3_4_pct,
          100.0*AVG((EXISTS(SELECT 1 FROM n WHERE n.customer_id=first.customer_id AND wk IN (5,6)))::INT) AS active_wk5_6_pct,
          100.0*AVG((EXISTS(SELECT 1 FROM n WHERE n.customer_id=first.customer_id AND wk IN (7,8)))::INT) AS active_wk7_8_pct
        FROM first WHERE f<=2 GROUP BY 1 ORDER BY 1"""), "habit_retention")

    # Bonus 1: do night users order more by day? Day orders per user per 8 weeks, before vs after launch.
    save(q("""WITH nu AS (SELECT DISTINCT customer_id FROM orders_clean WHERE daypart='night' AND since_launch),
      t AS (SELECT c.customer_id, (c.customer_id IN (SELECT customer_id FROM nu)) AS night_user,
              COUNT(o.order_id) FILTER (WHERE NOT since_launch AND daypart='day') AS pre,
              COUNT(o.order_id) FILTER (WHERE since_launch AND daypart='day') AS post
            FROM customers c LEFT JOIN orders_clean o USING (customer_id) GROUP BY 1,2)
      SELECT night_user, COUNT(*) AS users, AVG(pre) AS day_orders_before, AVG(post) AS day_orders_after,
             AVG(post-pre) AS change FROM t GROUP BY 1 ORDER BY 1"""), "day_behaviour")

    # Bonus 2: 4-week night demand forecast by city, chosen by a 2-week holdout.
    d = q("""SELECT CAST(ts_ist AS DATE) AS d, city, COUNT(*) AS y FROM orders_clean
             WHERE daypart='night' AND since_launch GROUP BY 1,2 ORDER BY 1,2""")
    d["d"] = pd.to_datetime(d.d); d["dow"] = d.d.dt.dayofweek

    def fc(train, dates, method):
        if method == "last_week":
            base = train[train.d > train.d.max()-pd.Timedelta(days=7)].set_index("dow").y
            return np.array([base[x.dayofweek] for x in dates])
        if method == "weekday_avg_4wk":
            r = train[train.d > train.d.max()-pd.Timedelta(days=28)]
            f = r.groupby("dow").y.mean()
            return np.array([f[x.dayofweek] for x in dates])
        t = (train.d-train.d.min()).dt.days.to_numpy()
        b, a = np.polyfit(t, np.log(train.y), 1)
        resid = np.log(train.y)-(a+b*t); f = resid.groupby(train.dow).mean()
        return np.array([np.exp(a+b*(x-train.d.min()).days+f[x.dayofweek]) for x in dates])

    cut = pd.Timestamp("2026-11-08"); bt = []
    for m in ["last_week","weekday_avg_4wk","log_trend"]:
        err = act = 0
        for _, g in d.groupby("city"):
            tr, te = g[g.d<=cut], g[g.d>cut]
            err += np.abs(fc(tr, list(te.d), m)-te.y.to_numpy()).sum(); act += te.y.sum()
        bt.append(dict(method=m, wape_pct=100*err/act))
    bt = pd.DataFrame(bt).sort_values("wape_pct"); save(bt, "forecast_backtest")
    best = bt.method.iloc[0]
    fut = list(pd.date_range(d.d.max()+pd.Timedelta(days=1), periods=28))
    rows = []
    for city, g in d.groupby("city"):
        tr, te = g[g.d<=cut], g[g.d>cut]
        sd = np.std(te.y.to_numpy()-fc(tr, list(te.d), best), ddof=1)
        for x, v in zip(fut, fc(g, fut, best)):
            rows.append(dict(date=x.date(), city=city, forecast=v, lo80=max(v-1.28*sd,0), hi80=v+1.28*sd))
    f = pd.DataFrame(rows); f.to_csv(OUT/"forecast_daily.csv", index=False)
    f["week"] = (pd.to_datetime(f.date)-fut[0]).dt.days//7+1
    save(f.pivot_table(index="week", columns="city", values="forecast", aggfunc="sum").reset_index(), "forecast_weekly")

    # Cleaning impact: what the headline numbers would be if a fix were skipped.
    save(q("""SELECT 'correct (IST)' AS version,
        100.0*AVG((hour(ts_ist)<4)::INT) FILTER (WHERE ts_ist>=TIMESTAMP '2026-09-28') AS night_share_pct
        FROM clean_rows WHERE status='DELIVERED'
      UNION ALL SELECT 'UTC rows left unconverted',
        100.0*AVG((hour(u)<4)::INT) FILTER (WHERE u>=TIMESTAMP '2026-09-28')
        FROM (SELECT CASE WHEN r.created_at LIKE '%Z' THEN strptime(r.created_at,'%Y-%m-%dT%H:%M:%SZ')
                     ELSE strptime(r.created_at,'%Y-%m-%d %H:%M:%S') END AS u
              FROM (SELECT DISTINCT order_id, ANY_VALUE(created_at) AS created_at FROM raw_orders
                    WHERE status='DELIVERED' AND is_test='False' GROUP BY 1) r)"""), "cleaning_impact")

if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv)>1 else ROOT/"data")
