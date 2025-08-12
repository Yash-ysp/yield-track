from __future__ import annotations
from datetime import date
from typing import Dict, Any, List
import os
import math
import time
import json

import pandas as pd
import requests
from tenacity import retry, stop_after_attempt, wait_exponential

from .utils import get_env, get_state_coords

# ---- USDA NASS Quick Stats (Yields) ----
# We will query annual YIELD at state (agg_level_desc=STATE), filtered by crop and year range.
# API returns records where the numeric value is under "Value" as a string (may include commas or flags).
# Docs + ecosystem confirm endpoint & shape. (We keep params simple & predictable.)

USDA_API_BASE = "https://quickstats.nass.usda.gov/api/api_GET/"

# ---- Open-Meteo (Historical Weather) ----
# No key; daily variables: precipitation_sum (mm), temperature_2m_mean (°C)
OPEN_METEO_BASE = "https://archive-api.open-meteo.com/v1/archive"

# ----------- Helpers -----------

def _to_numeric(s: pd.Series) -> pd.Series:
    """Coerce USDA 'Value' strings like '1,234' or '(D)' to numeric, NaN if not parseable."""
    return (
        s.astype(str)
         .str.replace(",", "", regex=False)
         .str.extract(r"([-+]?\d*\.?\d+)", expand=False)
         .astype(float)
    )

@retry(stop=stop_after_attempt(3), wait=wait_exponential(min=1, max=8))
def _get_json(url: str, params: Dict[str, Any]) -> Dict[str, Any]:
    r = requests.get(url, params=params, timeout=60)
    r.raise_for_status()
    return r.json()

def _save_csv(df: pd.DataFrame, path: str):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    df.to_csv(path, index=False)

# ----------- USDA: Yield by crop/state/year -----------

def extract_usda_yield(
    crop_name: str,
    state_alpha: str,
    start_year: int,
    end_year: int,
) -> pd.DataFrame:
    """
    Pull annual yield for a crop at STATE level from USDA Quick Stats.
    We filter to statisticcat_desc=YIELD and agg_level_desc=STATE.
    Unit varies by crop (e.g., 'BU / ACRE' for corn); we'll carry it through and standardize later.
    """
    api_key = get_env("USDA_API_KEY")
    if not api_key:
        raise RuntimeError("USDA_API_KEY missing in .env")

    params = {
        "key": api_key,
        "commodity_desc": crop_name.upper(),   # e.g., CORN, WHEAT, COTTON
        "statisticcat_desc": "YIELD",
        "agg_level_desc": "STATE",
        "state_alpha": state_alpha.upper(),
        "source_desc": "SURVEY",               # keep it consistent
        "frequency_desc": "ANNUAL",            # annual stats
        "year__GE": start_year,
        "year__LE": end_year,
        "format": "JSON",
    }

    data = _get_json(USDA_API_BASE, params)
    rows: List[Dict[str, Any]] = data.get("data", [])

    if not rows:
        return pd.DataFrame(columns=["date", "region_code", "crop_name", "yield_value", "unit_desc"])

    df = pd.json_normalize(rows)
    # Expect columns including: "year", "state_alpha", "commodity_desc", "Value", "unit_desc"
    df = df.rename(
        columns={
            "year": "year",
            "state_alpha": "region_code",
            "commodity_desc": "crop_name",
            "unit_desc": "unit_desc",
            "Value": "yield_value_raw",
        }
    )

    # Clean numeric
    df["yield_value"] = _to_numeric(df["yield_value_raw"])
    # Convert year -> ISO date (we treat as end-of-year for consistency)
    df["date"] = pd.to_datetime(df["year"].astype(str) + "-12-31")
    out = df[["date", "region_code", "crop_name", "yield_value", "unit_desc"]].sort_values(["date"])
    return out

# ----------- Open-Meteo: Daily precip & mean temp by state centroid -----------

def extract_weather(
    state_alpha: str,
    start_date: date,
    end_date: date,
) -> pd.DataFrame:
    """
    Fetch daily precipitation_sum (mm) and temperature_2m_mean (°C) from Open-Meteo
    for the state's centroid between start_date and end_date.
    """
    lat, lon = get_state_coords(state_alpha.upper())

    params = {
        "latitude": lat,
        "longitude": lon,
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "daily": ["precipitation_sum", "temperature_2m_mean"],
        "timezone": "auto",
    }

    data = _get_json(OPEN_METEO_BASE, params)

    # Expect structure: {"daily": {"time": [...], "precipitation_sum": [...], "temperature_2m_mean": [...]} }
    daily = data.get("daily", {})
    if not daily or "time" not in daily:
        return pd.DataFrame(columns=["date", "region_code", "precip_mm", "temp_c"])

    df = pd.DataFrame({
        "date": pd.to_datetime(daily["time"]),
        "precip_mm": daily.get("precipitation_sum"),
        "temp_c": daily.get("temperature_2m_mean"),
    })
    df["region_code"] = state_alpha.upper()
    return df[["date", "region_code", "precip_mm", "temp_c"]].sort_values(["date"])

# ----------- Public runner (Step 2) -----------

def run_extract(
    crop_name: str,
    state_alpha: str,
    start_year: int,
    end_year: int,
):
    """
    Main entry: extract yield (annual) and weather (daily).
    Saves to CSV under data/raw/ so you can proceed even before setting up the database.
    """
    # 1) USDA annual yield (use end-of-year dates)
    ydf = extract_usda_yield(crop_name, state_alpha, start_year, end_year)

    # 2) Weather for full date window (01-01 to 12-31)
    start_date = date(start_year, 1, 1)
    end_date = date(end_year, 12, 31)
    wdf = extract_weather(state_alpha, start_date, end_date)

    # Save raw CSVs (so you can inspect them easily)
    y_path = f"data/raw/yield_{crop_name.upper()}_{state_alpha}_{start_year}_{end_year}.csv"
    w_path = f"data/raw/weather_{state_alpha}_{start_year}_{end_year}.csv"
    _save_csv(ydf, y_path)
    _save_csv(wdf, w_path)

    print(f"[extract] Saved yield -> {y_path}  rows={len(ydf)}")
    print(f"[extract] Saved weather -> {w_path} rows={len(wdf)}")
