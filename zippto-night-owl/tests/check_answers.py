"""Second, independent implementation of the 12 answers in pandas. Fails if it disagrees with the SQL.
python tests/check_answers.py <raw data folder>"""
import sys, pathlib
import numpy as np, pandas as pd
ROOT = pathlib.Path(__file__).resolve().parents[1]; D = pathlib.Path(sys.argv[1]); O = ROOT/"outputs"
o = pd.read_csv(D/"orders.csv")
utc = o.created_at.str.endswith("Z")
o["t"] = pd.to_datetime(o.created_at.str.replace("T"," ").str.rstrip("Z")) + pd.to_timedelta(np.where(utc,330,0), unit="min")
o["city"] = o.city.str.strip().str.lower().replace({"bangalore":"bengaluru","blr":"bengaluru","bombay":"mumbai","gurgaon":"gurugram","hyd":"hyderabad"}).str.title()
keys = [c for c in o.columns if c not in ("created_at","source_system")]
u = o.drop_duplicates(keys)
assert u.order_id.is_unique
r = u[(u.status=="REFUNDED") & ~u.is_test]
ref = pd.Series(-r.gmv.to_numpy(), index=r.order_id.str.removesuffix("-R"))
d = u[(u.status=="DELIVERED") & ~u.is_test].copy()
d["ref"] = d.order_id.map(ref).fillna(0)
p = d[d.t >= "2026-09-28"].copy()
p["night"] = p.t.dt.hour < 4
h = p.t.dt.hour
rider = np.select([h<4, h<6, h<22], [58,42,34], 42)
p["cm0"] = .22*(p.gmv-p.discount)+p.delivery_fee-rider-7
nights = (p.t.max().normalize()-pd.Timestamp("2026-09-28")).days+1
store_total = 2300*16*nights
g = p.groupby("night")
cm_night = (p[p.night].cm0.sum()-store_total)/p.night.sum()
e = pd.read_csv(D/"experiment_assignment.csv")
per = p[p.night].customer_id.map(e.set_index("customer_id").experiment_group).value_counts()/e.experiment_group.value_counts()
city_night = p[p.night].groupby("city").cm0.sum()
city_cm = (city_night - 4*nights*2300)/p[p.night].city.value_counts()
cust = p[p.night].customer_id.value_counts()

def sql(n): return pd.read_csv(O/f"q{n:02d}.csv")
def same(a,b,tol=0.006):
    assert np.allclose(np.asarray(a,float), np.asarray(b,float), atol=tol), (a,b)
same(len(d), sql(1).iloc[0,0])
net = (p.groupby("city").gmv.sum()-p.groupby("city").ref.sum()).sort_values(ascending=False)
assert list(net.index)==list(sql(2).city); same(net, sql(2).net_gmv, .05)
same(100*p.night.mean(), sql(3).iloc[0,0])
same(g.gmv.mean().reindex([True,False]), sql(4).aov)
same(100*(p.delivered_minutes<=p.promised_minutes).groupby(p.night).mean().reindex([True,False]), sql(5).on_time_pct)
same([cm_night, p[~p.night].cm0.mean()], sql(6).cm_per_order)
assert city_cm.idxmin()==sql(7).city.iloc[0]
same(100*(cust>=2).mean(), sql(8).iloc[0,0])
same(100*(g.ref.sum()/g.gmv.sum()).reindex([True,False]), sql(9).refund_rate_pct)
same(len(o)-len(u), sql(10).iloc[0,0]); same(utc.sum(), sql(11).iloc[0,0])
same(per[["control","free_delivery"]], sql(12).night_orders_per_user, .0001)
print("All 12 answers match between SQL and pandas.")
