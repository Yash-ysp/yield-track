from sqlalchemy import create_engine, text
from dotenv import load_dotenv
import os

load_dotenv()
url = f"postgresql+psycopg2://{os.environ['DB_USER']}:{os.environ['DB_PASSWORD']}@{os.environ['DB_HOST']}:{os.environ['DB_PORT']}/{os.environ['DB_NAME']}"
engine = create_engine(url)

with engine.connect() as conn:
    q1 = text("""
        SELECT c.crop_name, d.year,
               AVG(f.yield_kg_per_ha) AS avg_yield_kg_ha,
               AVG(f.precip_year_mm)  AS avg_precip_mm
        FROM fact_yield_weather f
        JOIN dim_crop  c ON c.crop_id=f.crop_id
        JOIN dim_date  d ON d.date_id=f.date_id
        GROUP BY c.crop_name, d.year
        ORDER BY d.year, c.crop_name;
    """)
    rows = conn.execute(q1).fetchall()
    print("Crop × Year rollup:")
    for r in rows:
        print(r)
