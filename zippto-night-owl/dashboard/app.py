import pathlib
import pandas as pd
import plotly.express as px
import streamlit as st

HERE = pathlib.Path(__file__).parent
OUT = HERE.parent / "outputs"
st.set_page_config(page_title="Zippto Night Owl", layout="wide")

@st.cache_data
def load():
    d = pd.read_parquet(HERE / "data/orders.parquet")
    d["band"] = pd.cut(d.hr, [-1, 3, 5, 11, 17, 21, 23], labels=["00-04", "04-06", "06-12", "12-18", "18-22", "22-24"]).astype(str)
    d["week"] = pd.to_datetime(d.week_start).dt.strftime("%Y-%m-%d")
    d["on_time"] = d.delivered_minutes <= d.promised_minutes
    return d

df = load()
st.title("Zippto Night Owl")
st.caption("Delivered orders, cleaned, IST. Night = 00:00-04:00. Night delivery launched 28 Sep 2026. "
           "Margin follows the cost sheet (refunds not deducted).")

s = st.sidebar
cities = s.multiselect("City", sorted(df.city.unique()), placeholder="All cities")
bands = s.multiselect("Hour band (IST)", ["00-04", "04-06", "06-12", "12-18", "18-22", "22-24"], placeholder="All hours")
all_weeks = sorted(df.week.unique())
w0, w1 = s.select_slider("Week starting", all_weeks, value=("2026-09-28", all_weeks[-1]))
groups = s.multiselect("Experiment group", ["control", "free_delivery"], placeholder="Both groups")

f = df[df.week.between(w0, w1)]
if cities: f = f[f.city.isin(cities)]
if bands: f = f[f.band.isin(bands)]
if groups: f = f[f.experiment_group.isin(groups)]
if f.empty:
    st.info("No orders match these filters."); st.stop()

def kpis(x):
    n = x.customer_id.value_counts()
    return {"orders": len(x), "gmv": x.gmv.sum(), "aov": x.gmv.mean(), "margin_per_order": x.cm.mean(),
            "repeat_pct": 100 * (n >= 2).mean(), "on_time_pct": 100 * x.on_time.mean()}

def table(by):
    return pd.DataFrame([{**dict(zip(by, k)), **kpis(g)} for k, g in f.groupby(by)])

fmt = {"gmv": st.column_config.NumberColumn("GMV (₹)", format="%.0f"),
       "aov": st.column_config.NumberColumn("AOV (₹)", format="%.1f"),
       "margin_per_order": st.column_config.NumberColumn("Margin/order (₹)", format="%.2f"),
       "repeat_pct": st.column_config.NumberColumn("Repeat %", format="%.1f"),
       "on_time_pct": st.column_config.NumberColumn("On-time %", format="%.1f")}

k = kpis(f)
c = st.columns(6)
c[0].metric("Orders", f"{k['orders']:,}")
c[1].metric("GMV", f"₹{k['gmv']/1e7:.2f} cr")
c[2].metric("AOV", f"₹{k['aov']:.0f}")
c[3].metric("Margin / order", f"₹{k['margin_per_order']:.2f}")
c[4].metric("Repeat rate", f"{k['repeat_pct']:.1f}%", help="Customers with 2+ orders, within the current filters")
c[5].metric("On-time", f"{k['on_time_pct']:.1f}%", help="Night promise is 15 min, day is 10 min")

t_trend, t_margin, t_drill, t_exp, t_fc = st.tabs(["Weekly trend", "Margin", "Drill-down", "Experiment", "Forecast"])
colors = {"day": "#2a78d6", "night": "#eb6834", "control": "#2a78d6", "free_delivery": "#eb6834"}

with t_trend:
    w = table(["week", "daypart"])
    metric = st.selectbox("Measure", ["orders", "gmv", "aov", "margin_per_order", "repeat_pct", "on_time_pct"])
    st.plotly_chart(px.line(w, x="week", y=metric, color="daypart", markers=True, color_discrete_map=colors).update_xaxes(type="category"), width="stretch")

with t_margin:
    m = table(["city", "band"])
    st.plotly_chart(px.bar(m, x="band", y="margin_per_order", color="city", barmode="group",
                           category_orders={"band": ["00-04", "04-06", "06-12", "12-18", "18-22", "22-24"]}), width="stretch")
    st.dataframe(m, column_config=fmt, hide_index=True, width="stretch")

with t_drill:
    st.write("Pick a city, then a store, to get down to individual orders.")
    st.dataframe(table(["city"]), column_config=fmt, hide_index=True, width="stretch")
    city = st.selectbox("City to open", sorted(f.city.unique()))
    fc_ = f[f.city == city]
    st.dataframe(pd.DataFrame([{"store_id": i, **kpis(g)} for i, g in fc_.groupby("store_id")]),
                 column_config=fmt, hide_index=True, width="stretch")
    store = st.selectbox("Store to open", sorted(fc_.store_id.unique()))
    cols = ["order_id", "customer_id", "ts_ist", "experiment_group", "gmv", "discount", "delivery_fee",
            "refund", "promised_minutes", "delivered_minutes", "rider_cost", "store_cost", "cm"]
    st.dataframe(fc_[fc_.store_id == store][cols].sort_values("ts_ist", ascending=False).head(500),
                 hide_index=True, width="stretch")

with t_exp:
    st.caption("Night orders since launch. Full readout ignores the sidebar filters so the comparison stays randomised.")
    wk = pd.read_csv(OUT / "exp_weekly.csv")
    fig = px.line(wk, x="week", y="lift_pct", markers=True, title="Lift in night orders per assigned user, free vs control (%, 95% CI)")
    fig.update_traces(error_y=dict(type="data", symmetric=False, array=wk.hi_pct - wk.lift_pct, arrayminus=wk.lift_pct - wk.lo_pct))
    fig.add_hline(y=0, line_dash="dash")
    st.plotly_chart(fig, width="stretch")
    ef = pd.read_csv(OUT / "exp_effects.csv").drop(columns="lift_pct")
    ef["p"] = ef.p.map(lambda p: "<0.001" if p < 0.001 else f"{p:.3f}")
    st.dataframe(ef, hide_index=True, width="stretch")
    st.subheader("Randomisation checks")
    st.dataframe(pd.read_csv(OUT / "exp_balance.csv"), hide_index=True, width="stretch")

with t_fc:
    st.caption("Night orders, next 4 weeks (from 23 Nov 2026), 80% band. Assumes the current fee setup and no festivals.")
    fd = pd.read_csv(OUT / "forecast_daily.csv")
    if cities: fd = fd[fd.city.isin(cities)]
    st.plotly_chart(px.line(fd, x="date", y="forecast", color="city"), width="stretch")
    st.dataframe(fd, hide_index=True, width="stretch")
