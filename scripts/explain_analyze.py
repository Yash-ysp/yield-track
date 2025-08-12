from sqlalchemy import create_engine, text
from dotenv import load_dotenv
import os, time

load_dotenv()
url = f"postgresql+psycopg2://{os.environ['DB_USER']}:{os.environ['DB_PASSWORD']}@{os.environ['DB_HOST']}:{os.environ['DB_PORT']}/{os.environ['DB_NAME']}"
engine = create_engine(url)

QUERY = """
SELECT c.crop_name, d.year,
       AVG(f.yield_kg_per_ha) AS avg_yield_kg_ha,
       AVG(f.precip_year_mm)  AS avg_precip_mm
FROM fact_yield_weather f
JOIN dim_crop  c ON c.crop_id=f.crop_id
JOIN dim_date  d ON d.date_id=f.date_id
GROUP BY c.crop_name, d.year
ORDER BY d.year, c.crop_name;
"""
EXPLAIN = "EXPLAIN (ANALYZE, BUFFERS, VERBOSE) " + QUERY

with engine.connect() as conn:
    print("Running EXPLAIN ANALYZE…")
    plan_rows = conn.execute(text(EXPLAIN)).fetchall()

    print("\n--- Query Plan ---")
    for (line,) in plan_rows:
        print(line)

    total_line = next((l[0] for l in plan_rows if "Execution Time" in l[0] or "Total runtime" in l[0]), None)
    print("\n--- Summary ---")
    print(total_line or "Check plan above for total time.")

    t0 = time.perf_counter()
    rows = conn.execute(text(QUERY)).fetchall()
    t1 = time.perf_counter()
    print(f"Wall time (client): {(t1 - t0)*1000:.2f} ms, Rows returned: {len(rows)}")
