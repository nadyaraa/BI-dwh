-- DDL & Transformasi STG -> CLN untuk data transit risiko Selat Hormuz

CREATE TABLE IF NOT EXISTS cln.cln_transit_risk (
    transit_date                    DATE NOT NULL,
    vessel_name                     TEXT NOT NULL,
    transit_status                  TEXT NOT NULL,
    transit_status_group            TEXT NOT NULL,
    is_rerouted                     BOOLEAN NOT NULL,
    rerouted_raw                    TEXT NOT NULL,
    commodity_raw                   TEXT NOT NULL,
    commodity_clean                 TEXT NOT NULL,
    commodity_group                 TEXT NOT NULL,
    destination_raw                 TEXT NOT NULL,
    destination_clean               TEXT NOT NULL,
    destination_group               TEXT NOT NULL,
    total_transit_cost_usd          NUMERIC(18, 2) NOT NULL,
    days_delayed                    INT NOT NULL,
    extra_fuel_tonnes               NUMERIC(18, 2) NOT NULL,
    reroute_penalty_usd             NUMERIC(18, 2) NOT NULL,
    estimated_cargo_value_usd       NUMERIC(18, 2) NOT NULL,
    total_asset_value_at_risk_usd   NUMERIC(18, 2) NOT NULL,
    batch_id                        TEXT NOT NULL,
    source_system                   TEXT NOT NULL,
    cleaned_at                      TIMESTAMP NOT NULL DEFAULT now()
);

-- Kolom tambahan. Aman dijalankan berulang.
ALTER TABLE cln.cln_transit_risk
    ADD COLUMN IF NOT EXISTS mmsi                        TEXT,
    ADD COLUMN IF NOT EXISTS flag                        TEXT NOT NULL DEFAULT 'Tidak diketahui',
    ADD COLUMN IF NOT EXISTS trade_tier                  TEXT NOT NULL DEFAULT 'Tidak diketahui',
    ADD COLUMN IF NOT EXISTS continent                   TEXT NOT NULL DEFAULT 'Tidak diketahui',
    ADD COLUMN IF NOT EXISTS naval_escort_status         TEXT NOT NULL DEFAULT 'Tidak diketahui',
    ADD COLUMN IF NOT EXISTS toll_usd                    NUMERIC(18, 2) NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS insurance_cost_usd          NUMERIC(18, 2) NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS insurance_premium_delta_pct NUMERIC(9, 2);

TRUNCATE TABLE cln.cln_transit_risk;

INSERT INTO cln.cln_transit_risk (
    transit_date,
    vessel_name,
    transit_status,
    transit_status_group,
    is_rerouted,
    rerouted_raw,
    commodity_raw,
    commodity_clean,
    commodity_group,
    destination_raw,
    destination_clean,
    destination_group,
    total_transit_cost_usd,
    days_delayed,
    extra_fuel_tonnes,
    reroute_penalty_usd,
    estimated_cargo_value_usd,
    total_asset_value_at_risk_usd,
    mmsi,
    flag,
    trade_tier,
    continent,
    naval_escort_status,
    toll_usd,
    insurance_cost_usd,
    insurance_premium_delta_pct,
    batch_id,
    source_system
)
SELECT
    TRIM("date")::DATE AS transit_date,
    TRIM(vessel_name) AS vessel_name,
    TRIM(transit_status) AS transit_status,
    CASE
        WHEN TRIM(transit_status) = 'Passed' THEN 'Passed'
        WHEN TRIM(transit_status) = 'Rerouted' THEN 'Rerouted'
        ELSE 'Blocked/Waiting'
    END AS transit_status_group,
    CASE
        WHEN TRIM(rerouted) ILIKE 'Yes%' THEN TRUE
        ELSE FALSE
    END AS is_rerouted,
    TRIM(rerouted) AS rerouted_raw,
    TRIM(commodity) AS commodity_raw,
    CASE
        WHEN TRIM(commodity) = 'Crude Oil Tanker' THEN 'Crude Oil'
        ELSE TRIM(commodity)
    END AS commodity_clean,
    CASE
        WHEN TRIM(commodity) IN ('LNG Carrier', 'Crude Oil Tanker', 'Crude Oil') THEN 'Energy'
        WHEN TRIM(commodity) IN ('Bulk Carrier', 'Container Ship') THEN 'Dry & Container'
        ELSE 'Mixed/Various'
    END AS commodity_group,
    TRIM(destination) AS destination_raw,
    CASE
        WHEN TRIM(destination) IN ('Hidden', 'Hidden/Private') THEN 'Hidden/Private'
        ELSE TRIM(destination)
    END AS destination_clean,
    CASE
        WHEN TRIM(destination) IN ('Hidden', 'Hidden/Private') THEN 'Masked/Hidden'
        WHEN TRIM(destination) = 'Global Port' THEN 'Generic/Global'
        ELSE 'Named Port'
    END AS destination_group,
    NULLIF(TRIM(total_transit_cost_usd), '')::NUMERIC(18, 2) AS total_transit_cost_usd,
    NULLIF(TRIM(days_delayed), '')::NUMERIC::INT AS days_delayed,
    NULLIF(TRIM(extra_fuel_tonnes), '')::NUMERIC(18, 2) AS extra_fuel_tonnes,
    NULLIF(TRIM(reroute_penalty_usd), '')::NUMERIC(18, 2) AS reroute_penalty_usd,
    NULLIF(TRIM(estimated_cargo_value_usd), '')::NUMERIC(18, 2) AS estimated_cargo_value_usd,
    NULLIF(TRIM(total_asset_value_at_risk_usd), '')::NUMERIC(18, 2) AS total_asset_value_at_risk_usd,
    NULLIF(TRIM(mmsi), '') AS mmsi,
    COALESCE(NULLIF(TRIM(flag), ''), 'Tidak diketahui') AS flag,
    COALESCE(NULLIF(TRIM(trade_tier), ''), 'Tidak diketahui') AS trade_tier,
    COALESCE(NULLIF(TRIM(continent), ''), 'Tidak diketahui') AS continent,
    COALESCE(NULLIF(TRIM(naval_escort_status), ''), 'Tidak diketahui') AS naval_escort_status,
    COALESCE(NULLIF(regexp_replace(TRIM(toll_usd), '[^0-9.\-]', '', 'g'), '')::NUMERIC(18, 2), 0) AS toll_usd,
    COALESCE(NULLIF(regexp_replace(TRIM(insurance_cost_usd), '[^0-9.\-]', '', 'g'), '')::NUMERIC(18, 2), 0) AS insurance_cost_usd,
    NULLIF(regexp_replace(TRIM(insurance_premium_delta_pct), '[^0-9.\-]', '', 'g'), '')::NUMERIC(9, 2) AS insurance_premium_delta_pct,
    batch_id,
    source_system
FROM stg.stg_transit_risk_raw
WHERE NULLIF(TRIM("date"), '') IS NOT NULL
  AND NULLIF(TRIM(vessel_name), '') IS NOT NULL;
