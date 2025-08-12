import pandas as pd
from sqlalchemy import text
from dotenv import load_dotenv
import os

from .utils import get_engine

load_dotenv()

def load_dimensions(fact_df: pd.DataFrame):
    """
    Idempotent inserts into dim tables using ON CONFLICT DO NOTHING
    so reruns won't fail with UNIQUE constraint errors.
    """
    eng = get_engine()

    # Distinct values from incoming fact DF
    crops   = sorted(fact_df["crop_name"].dropna().astype(str).unique())
    regions = sorted(fact_df["region_code"].dropna().astype(str).unique())
    dates_s = pd.to_datetime(fact_df["date"].dropna().unique())

    with eng.begin() as conn:
        # --- CROPS ---
        if crops:
            conn.execute(
                text("""
                    INSERT INTO dim_crop (crop_name)
                    VALUES (:name)
                    ON CONFLICT (crop_name) DO NOTHING
                """),
                [{"name": c} for c in crops]
            )

        # --- REGIONS ---
        if regions:
            conn.execute(
                text("""
                    INSERT INTO dim_region (region_code)
                    VALUES (:code)
                    ON CONFLICT (region_code) DO NOTHING
                """),
                [{"code": r} for r in regions]
            )

        # --- DATES ---
        if len(dates_s) > 0:
            df_dates = pd.DataFrame({"date_id": dates_s})
            df_dates["year"]  = df_dates["date_id"].dt.year
            df_dates["month"] = df_dates["date_id"].dt.month
            season_map = {1:"Winter",2:"Winter",3:"Spring",4:"Spring",5:"Spring",6:"Summer",
                          7:"Summer",8:"Summer",9:"Fall",10:"Fall",11:"Fall",12:"Winter"}
            df_dates["season"] = df_dates["month"].map(season_map)

            conn.execute(
                text("""
                    INSERT INTO dim_date (date_id, year, month, season)
                    VALUES (:date_id, :year, :month, :season)
                    ON CONFLICT (date_id) DO NOTHING
                """),
                [
                    {
                        "date_id": d.date(),      # cast to date for the DATE PK
                        "year":   int(y),
                        "month":  int(m),
                        "season": s
                    }
                    for d, y, m, s in zip(
                        df_dates["date_id"],
                        df_dates["year"],
                        df_dates["month"],
                        df_dates["season"]
                    )
                ]
            )

def load_fact(fact_df: pd.DataFrame):
    """
    Idempotent load for fact_yield_weather:
    - Map natural keys to surrogate IDs
    - Stage rows in a temp table
    - UPSERT into target (ON CONFLICT DO UPDATE)
    """
    eng = get_engine()

    # 1) Map to dim IDs
    with eng.begin() as conn:
        crops   = pd.read_sql("SELECT crop_id, crop_name FROM dim_crop", conn)
        regions = pd.read_sql("SELECT region_id, region_code FROM dim_region", conn)
        dates   = pd.read_sql("SELECT date_id FROM dim_date", conn, parse_dates=["date_id"])

    df = fact_df.merge(crops, on="crop_name", how="left") \
                .merge(regions, on="region_code", how="left") \
                .merge(dates.rename(columns={"date_id": "date"}), on="date", how="left") \
                .rename(columns={"date": "date_id"})

    # Keep target columns & cast date to DATE (not TIMESTAMP)
    df = df[[
        "date_id","region_id","crop_id",
        "yield_value","unit_desc","yield_kg_per_ha",
        "precip_year_mm","temp_year_c","rainfall_imputed_days"
    ]].copy()
    df["date_id"] = pd.to_datetime(df["date_id"]).dt.date  # ensure DATE type

    if df.empty:
        print("[load] fact: nothing to load")
        return

    # 2) Stage into a temporary table and UPSERT
    with eng.begin() as conn:
        # create a session-local temp table with same columns
        conn.execute(text("""
            CREATE TEMP TABLE tmp_fyw (
                date_id DATE,
                region_id INT,
                crop_id INT,
                yield_value NUMERIC,
                unit_desc TEXT,
                yield_kg_per_ha NUMERIC,
                precip_year_mm NUMERIC,
                temp_year_c NUMERIC,
                rainfall_imputed_days INT
            ) ON COMMIT DROP;
        """))

        # load dataframe into the temp table
        df.to_sql("tmp_fyw", conn, if_exists="append", index=False)

        # upsert from temp -> target
        conn.execute(text("""
            INSERT INTO fact_yield_weather (
                date_id, region_id, crop_id,
                yield_value, unit_desc, yield_kg_per_ha,
                precip_year_mm, temp_year_c, rainfall_imputed_days
            )
            SELECT
                t.date_id, t.region_id, t.crop_id,
                t.yield_value, t.unit_desc, t.yield_kg_per_ha,
                t.precip_year_mm, t.temp_year_c, t.rainfall_imputed_days
            FROM tmp_fyw t
            ON CONFLICT (date_id, region_id, crop_id)
            DO UPDATE SET
                yield_value = EXCLUDED.yield_value,
                unit_desc = EXCLUDED.unit_desc,
                yield_kg_per_ha = EXCLUDED.yield_kg_per_ha,
                precip_year_mm = EXCLUDED.precip_year_mm,
                temp_year_c = EXCLUDED.temp_year_c,
                rainfall_imputed_days = EXCLUDED.rainfall_imputed_days;
        """))

    print(f"[load] ✅ Upserted {len(df)} fact rows")


def run_load(curated_csv_path: str):
    fact_df = pd.read_csv(curated_csv_path, parse_dates=["date"])
    load_dimensions(fact_df)
    load_fact(fact_df)
    print("[load] ✅ Data loaded to RDS")
