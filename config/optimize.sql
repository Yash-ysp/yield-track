CREATE INDEX IF NOT EXISTS idx_fyw_crop_date   ON fact_yield_weather (crop_id, date_id);
CREATE INDEX IF NOT EXISTS idx_fyw_region_date ON fact_yield_weather (region_id, date_id);
CREATE INDEX IF NOT EXISTS idx_dim_date_sy     ON dim_date (season, year);
