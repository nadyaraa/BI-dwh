CREATE TABLE IF NOT EXISTS stg.stg_transit_risk_raw (
  "date"                        TEXT,
  vessel_name                   TEXT,
  transit_status                TEXT,
  rerouted                      TEXT,
  commodity                     TEXT,
  destination                   TEXT,
  total_transit_cost_usd        TEXT,
  days_delayed                  TEXT,
  extra_fuel_tonnes             TEXT,
  reroute_penalty_usd           TEXT,
  estimated_cargo_value_usd     TEXT,
  total_asset_value_at_risk_usd TEXT,
  batch_id       TEXT NOT NULL,
  source_system  TEXT NOT NULL,
  extracted_at   TIMESTAMP NOT NULL DEFAULT now()
);

-- Kolom tambahan (komponen biaya, asuransi, pengawalan, bendera, benua). Aman dijalankan berulang.
ALTER TABLE stg.stg_transit_risk_raw
  ADD COLUMN IF NOT EXISTS mmsi                        TEXT,
  ADD COLUMN IF NOT EXISTS flag                        TEXT,
  ADD COLUMN IF NOT EXISTS trade_tier                  TEXT,
  ADD COLUMN IF NOT EXISTS toll_usd                    TEXT,
  ADD COLUMN IF NOT EXISTS insurance_premium_delta_pct TEXT,
  ADD COLUMN IF NOT EXISTS insurance_cost_usd          TEXT,
  ADD COLUMN IF NOT EXISTS naval_escort_status         TEXT,
  ADD COLUMN IF NOT EXISTS continent                   TEXT;

CREATE TABLE IF NOT EXISTS stg.stg_hormuz_transits_raw (
  raw_id        BIGSERIAL PRIMARY KEY,
  payload       JSONB NOT NULL,
  http_status   INT,
  batch_id      TEXT NOT NULL,
  source_system TEXT NOT NULL,
  extracted_at  TIMESTAMP NOT NULL DEFAULT now()
);
