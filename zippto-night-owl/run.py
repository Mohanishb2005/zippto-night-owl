"""Rebuild every number: python run.py --data <folder with raw CSVs>"""
import argparse, re, pathlib, duckdb

ROOT = pathlib.Path(__file__).parent

def build(data):
    con = duckdb.connect()
    con.execute((ROOT / "sql/01_clean.sql").read_text().replace("{data}", str(data)))
    return con

def named_queries(path):
    parts = re.split(r"^-- name: (\w+)\n", path.read_text(), flags=re.M)[1:]
    return dict(zip(parts[::2], parts[1::2]))

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--data", default="data")
    con = build(ap.parse_args().data)
    out = ROOT / "outputs"
    for name, sql in named_queries(ROOT / "sql/02_questions.sql").items():
        df = con.execute(sql).df(); df.to_csv(out / f"{name}.csv", index=False)
        print(f"\n== {name} ==\n{df.to_string(index=False)}")
    con.execute(f"""COPY (SELECT order_id, customer_id, store_id, city, ts_ist, hr, daypart, since_launch, week_start,
        experiment_group, gmv, discount, delivery_fee, refund, promised_minutes, delivered_minutes,
        net_revenue, rider_cost, packaging_cost, store_cost, cm FROM orders_clean ORDER BY ts_ist)
        TO '{ROOT}/dashboard/data/orders.parquet' (FORMAT parquet, COMPRESSION zstd)""")
