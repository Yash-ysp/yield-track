from pathlib import Path
from scripts.load import run_load

curated = sorted(Path("data/curated").glob("fact_yield_weather_*.csv"))
assert curated, "No curated CSVs found in data/curated"
latest = str(curated[-1])
print(f"[load] Loading: {latest}")
run_load(latest)
