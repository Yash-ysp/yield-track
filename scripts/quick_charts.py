import os
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
import pandas as pd
import matplotlib.pyplot as plt

load_dotenv()
url = f"postgresql+psycopg2://{os.environ['DB_USER']}:{os.environ['DB_PASSWORD']}@{os.environ['DB_HOST']}:{os.environ['DB_PORT']}/{os.environ['DB_NAME']}"
engine = create_engine(url)

# 1) Pull a tidy rollup from DB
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
with engine.connect() as conn:
    df = pd.read_sql(text(QUERY), conn)

print(df.head())

# 2) Line chart: avg yield by year (first crop only if you have many)
crop = df["crop_name"].iloc[0]
dfc = df[df["crop_name"] == crop].sort_values("year")
plt.figure()
plt.plot(dfc["year"], dfc["avg_yield_kg_ha"], marker="o")
plt.title(f"Average Yield (kg/ha) by Year — {crop}")
plt.xlabel("Year")
plt.ylabel("Avg Yield (kg/ha)")
plt.tight_layout()
plt.show()

# 3) Scatter: yield vs annual rainfall (same crop)
plt.figure()
plt.scatter(dfc["avg_precip_mm"], dfc["avg_yield_kg_ha"])
plt.title(f"Yield vs Annual Rainfall — {crop}")
plt.xlabel("Annual Rainfall (mm)")
plt.ylabel("Avg Yield (kg/ha)")
plt.tight_layout()
plt.show()
