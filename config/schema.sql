-- Dimensions
CREATE TABLE IF NOT EXISTS dim_crop (
  crop_id SERIAL PRIMARY KEY,
  crop_name TEXT UNIQUE NOT NULL
);

CREATE TABLE IF NOT EXISTS dim_region (
  region_id SERIAL PRIMARY KEY,
  region_code TEXT UNIQUE NOT NULL
);

CREATE TABLE IF NOT EXISTS dim_date (
  date_id DATE PRIMARY KEY,
  year INT NOT NULL,
  month INT NOT NULL,
  season TEXT NOT NULL
);

-- Fact
CREATE TABLE IF NOT EXISTS fact_yield_weather (
  date_id DATE REFERENCES dim_date(date_id),
  region_id INT REFERENCES dim_region(region_id),
  crop_id INT REFERENCES dim_crop(crop_id),
  yield_value NUMERIC,
  unit_desc TEXT,
  yield_kg_per_ha NUMERIC,
  precip_year_mm NUMERIC,
  temp_year_c NUMERIC,
  rainfall_imputed_days INT,
  PRIMARY KEY (date_id, region_id, crop_id)
);
