from __future__ import annotations
from dataclasses import dataclass
from typing import Tuple, Dict
from pathlib import Path
import math

import pandas as pd

# ----------------------------
# Config: paths & helpers
# ----------------------------

RAW_DIR = Path("data/raw")
STAGED_DIR = Path("data/staged")
CURATED_DIR = Path("data/curated")

STAGED_DIR.mkdir(parents=True, exist_ok=True)
CURATED_DIR.mkdir(parents=True, exist_ok=True)

def read_raw_yield(crop: str, state: str, start_year: int, end_year: int) -> pd.DataFrame:
    path = RAW_DIR / f"yield_{crop.upper()}_{state.upper()}_{start_year}_{end_year}.csv"
    if not path.exists():
        raise FileNotFoundError(f"Missing raw yield file: {path}")
    df = pd.read_csv(path, parse_dates=["date"])
    return df

def read_raw_weather(state: str, start_year: int, end_year: int) -> pd.DataFrame:
    path = RAW_DIR / f"weather_{state.upper()}_{start_year}_{end_year}.csv"
    if not path.exists():
        raise FileNotFoundError(f"Missing raw weather file: {path}")
    df = pd.read_csv(path, parse_dates=["date"])
    return df

# ----------------------------
# Yield unit normalization
# ----------------------------
# We’ll standardize yield to kg/ha when possible. If unit is already per hectare in kg, we pass it through.
# For “BU / ACRE”, we convert bushels→kg (crop-specific) and acre→hectare.
# NOTE: These are common reference weights; ok for portfolio project.
BUSHEL_KG = {
    "CORN": 25.4012,    # kg per bushel (56 lb)
    "WHEAT": 27.2155,   # kg per bushel (60 lb)
    "SOYBEANS": 27.2155 # also commonly 60 lb
}
ACRE_TO_HA = 0.404686

def normalize_yield_kg_ha(row: pd.Series) -> float | None:
    val = row.get("yield_value")
    unit = str(row.get("unit_desc") or "").upper().strip()
    crop = str(row.get("crop_name") or "").upper().strip()
    if pd.isna(val):
        return None

    # Already in KG / HA?
    if "KG" in unit and "HA" in unit:
        return float(val)

    # BU / ACRE → KG / HA (if crop weight known)
    if "BU" in unit and "ACRE" in unit and crop in BUSHEL_KG:
        kg_per_bushel = BUSHEL_KG[crop]
        # (bushels/acre) * (kg/bushel) / (acre_to_ha) => kg/ha
        return float(val) * kg_per_bushel / ACRE_TO_HA

    # LB / ACRE → KG / HA
    if ("LB" in unit or "POUND" in unit) and "ACRE" in unit:
        kg_per_acre = float(val) * 0.45359237
        return kg_per_acre / ACRE_TO_HA

    # If unknown unit, return as-is (you can expand mapping later)
    return float(val)

# ----------------------------
# Cleaning functions
# ----------------------------

def clean_yield(df: pd.DataFrame) -> pd.DataFrame:
    before = len(df)
    df = df.dropna(subset=["date", "region_code", "crop_name"])
    # standardize names
    df["crop_name"] = df["crop_name"].astype(str).str.strip().str.upper()
    df["region_code"] = df["region_code"].astype(str).str.strip().str.upper()
    # numeric
    df["yield_value"] = pd.to_numeric(df["yield_value"], errors="coerce")
    # dedupe on (date, region, crop)
    df = df.drop_duplicates(subset=["date", "region_code", "crop_name"], keep="first")
    # normalize to kg/ha where possible
    df["yield_kg_per_ha"] = df.apply(normalize_yield_kg_ha, axis=1)
    after = len(df)
    print(f"[transform] yield cleaned: {before} -> {after} rows")
    return df[["date", "region_code", "crop_name", "yield_value", "unit_desc", "yield_kg_per_ha"]]

def impute_and_clean_weather(df: pd.DataFrame) -> pd.DataFrame:
    before = len(df)
    df = df.dropna(subset=["date", "region_code"])
    df["region_code"] = df["region_code"].astype(str).str.strip().str.upper()

    # Ensure numeric
    df["precip_mm"] = pd.to_numeric(df["precip_mm"], errors="coerce")
    df["temp_c"] = pd.to_numeric(df["temp_c"], errors="coerce")

    # Monthly imputation for precip: fill missing precip by (region, month) average
    df["month"] = pd.to_datetime(df["date"]).dt.month
    grp_mean = df.groupby(["region_code", "month"])["precip_mm"].transform("mean")
    missing_before = df["precip_mm"].isna().sum()
    to_impute = df["precip_mm"].isna() & grp_mean.notna()
    df.loc[to_impute, "precip_mm"] = grp_mean[to_impute]
    df["rainfall_imputed"] = to_impute.fillna(False)
    missing_after = df["precip_mm"].isna().sum()

    # Deduplicate daily rows
    df = df.drop_duplicates(subset=["date", "region_code"], keep="first")

    after = len(df)
    print(f"[transform] weather cleaned: {before} -> {after} rows")
    print(f"[transform] rainfall missing: {missing_before} -> {missing_after} after monthly impute")

    return df[["date", "region_code", "precip_mm", "temp_c", "rainfall_imputed"]]

def aggregate_weather_annual(df: pd.DataFrame) -> pd.DataFrame:
    # Aggregate daily → annual by region: sum precip, mean temp
    df["year"] = pd.to_datetime(df["date"]).dt.year
    agg = (
        df.groupby(["region_code", "year"], as_index=False)
          .agg(precip_year_mm=("precip_mm", "sum"),
               temp_year_c=("temp_c", "mean"),
               rainfall_imputed_days=("rainfall_imputed", "sum"))
    )
    # Convert year → end-of-year date for alignment with annual yields
    agg["date"] = pd.to_datetime(agg["year"].astype(str) + "-12-31")
    return agg[["date", "region_code", "precip_year_mm", "temp_year_c", "rainfall_imputed_days"]]

def add_date_parts(df: pd.DataFrame) -> pd.DataFrame:
    df["year"] = pd.to_datetime(df["date"]).dt.year
    df["month"] = pd.to_datetime(df["date"]).dt.month
    # simple season map
    season_map = {1:"Winter",2:"Winter",3:"Spring",4:"Spring",5:"Spring",6:"Summer",
                  7:"Summer",8:"Summer",9:"Fall",10:"Fall",11:"Fall",12:"Winter"}
    df["season"] = df["month"].map(season_map)
    return df

# ----------------------------
# Public entry
# ----------------------------

def run_transform(crop: str, state: str, start_year: int, end_year: int) -> pd.DataFrame:
    # 1) Load raw CSVs
    raw_y = read_raw_yield(crop, state, start_year, end_year)
    raw_w = read_raw_weather(state, start_year, end_year)

    # 2) Clean yield & weather
    y = clean_yield(raw_y)
    w = impute_and_clean_weather(raw_w)

    # 3) Aggregate weather to annual to match annual yields
    w_year = aggregate_weather_annual(w)

    # 4) Filter datasets to the target year range (safety)
    y = y[(y["date"].dt.year >= start_year) & (y["date"].dt.year <= end_year)]
    w_year = w_year[(w_year["date"].dt.year >= start_year) & (w_year["date"].dt.year <= end_year)]

    # 5) Join annual yield with annual weather on (date, region)
    fact = pd.merge(
        y, w_year,
        on=["date", "region_code"],
        how="left"
    )

    # 6) Add date parts (year, month/season—month will always be 12 here, but added for completeness)
    fact = add_date_parts(fact)

    # 7) Save staged & curated outputs
    staged_y = STAGED_DIR / f"stg_yield_{crop.upper()}_{state.upper()}_{start_year}_{end_year}.csv"
    staged_w = STAGED_DIR / f"stg_weather_{state.upper()}_{start_year}_{end_year}.csv"
    curated_f = CURATED_DIR / f"fact_yield_weather_{crop.upper()}_{state.upper()}_{start_year}_{end_year}.csv"

    y.to_csv(staged_y, index=False)
    w.to_csv(staged_w, index=False)
    fact.to_csv(curated_f, index=False)

    print(f"[transform] wrote staged yield -> {staged_y} ({len(y)} rows)")
    print(f"[transform] wrote staged weather -> {staged_w} ({len(w)} rows)")
    print(f"[transform] wrote curated fact -> {curated_f} ({len(fact)} rows)")

    # Quick quality summary
    total_rows = len(fact)
    imputed_days = int(w["rainfall_imputed"].sum())
    print(f"[transform] rainfall imputed days (daily): {imputed_days}")
    if total_rows:
        missing_weather = fact["precip_year_mm"].isna().sum()
        print(f"[transform] fact rows missing weather agg: {missing_weather} / {total_rows}")

    return fact
