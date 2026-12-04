-- Load data dari CLN ke tabel Dimensi dan Fakta di DW (Selat Hormuz)

-- 1. Isi dw.dim_date berdasarkan tanggal unik di cln.cln_transit_risk
INSERT INTO dw.dim_date (
    date_key,
    full_date,
    year_num,
    quarter_num,
    month_num,
    month_name,
    day_of_month,
    day_of_week,
    day_name,
    is_weekend
)
SELECT DISTINCT
    TO_CHAR(transit_date, 'YYYYMMDD')::INT AS date_key,
    transit_date AS full_date,
    EXTRACT(YEAR FROM transit_date)::SMALLINT AS year_num,
    EXTRACT(QUARTER FROM transit_date)::SMALLINT AS quarter_num,
    EXTRACT(MONTH FROM transit_date)::SMALLINT AS month_num,
    TRIM(TO_CHAR(transit_date, 'Month')) AS month_name,
    EXTRACT(DAY FROM transit_date)::SMALLINT AS day_of_month,
    EXTRACT(DOW FROM transit_date)::SMALLINT AS day_of_week,
    TRIM(TO_CHAR(transit_date, 'Day')) AS day_name,
    CASE
        WHEN EXTRACT(DOW FROM transit_date) IN (0, 6) THEN TRUE
        ELSE FALSE
    END AS is_weekend
FROM cln.cln_transit_risk
ON CONFLICT (date_key) DO NOTHING;

-- 2. Isi dw.dim_destination
INSERT INTO dw.dim_destination (
    destination_raw,
    destination_clean,
    destination_group
)
SELECT DISTINCT
    destination_raw,
    destination_clean,
    destination_group
FROM cln.cln_transit_risk
ON CONFLICT (destination_raw) DO UPDATE
SET
    destination_clean = EXCLUDED.destination_clean,
    destination_group = EXCLUDED.destination_group;

-- 3. Isi dw.dim_commodity
INSERT INTO dw.dim_commodity (
    commodity_raw,
    commodity_clean,
    commodity_group
)
SELECT DISTINCT
    commodity_raw,
    commodity_clean,
    commodity_group
FROM cln.cln_transit_risk
ON CONFLICT (commodity_raw) DO UPDATE
SET
    commodity_clean = EXCLUDED.commodity_clean,
    commodity_group = EXCLUDED.commodity_group;

-- 4. Isi dw.dim_vessel (nama kapal + bendera dan MMSI terbaru)
INSERT INTO dw.dim_vessel (
    vessel_name,
    mmsi,
    flag
)
SELECT DISTINCT ON (vessel_name)
    vessel_name,
    mmsi,
    flag
FROM cln.cln_transit_risk
ORDER BY vessel_name, transit_date DESC
ON CONFLICT (vessel_name) DO UPDATE
SET
    mmsi = EXCLUDED.mmsi,
    flag = EXCLUDED.flag;

-- 5. Isi dw.dim_escort_status
INSERT INTO dw.dim_escort_status (naval_escort_status)
SELECT DISTINCT naval_escort_status
FROM cln.cln_transit_risk
ON CONFLICT (naval_escort_status) DO NOTHING;

-- 6. Isi dw.dim_trade_context
INSERT INTO dw.dim_trade_context (trade_tier, continent)
SELECT DISTINCT trade_tier, continent
FROM cln.cln_transit_risk
ON CONFLICT (trade_tier, continent) DO NOTHING;

-- 7. Isi ulang dw.fact_transit_risk dari cln.cln_transit_risk
TRUNCATE TABLE dw.fact_transit_risk;

INSERT INTO dw.fact_transit_risk (
    date_key,
    destination_sk,
    commodity_sk,
    vessel_sk,
    escort_sk,
    trade_context_sk,
    transit_status,
    transit_status_group,
    is_rerouted,
    rerouted_raw,
    total_transit_cost_usd,
    toll_usd,
    insurance_cost_usd,
    insurance_premium_delta_pct,
    days_delayed,
    extra_fuel_tonnes,
    reroute_penalty_usd,
    estimated_cargo_value_usd,
    total_asset_value_at_risk_usd,
    batch_id,
    source_system
)
SELECT
    dd.date_key,
    ddest.destination_sk,
    dcomm.commodity_sk,
    dv.vessel_sk,
    de.escort_sk,
    dtc.trade_context_sk,
    c.transit_status,
    c.transit_status_group,
    c.is_rerouted,
    c.rerouted_raw,
    c.total_transit_cost_usd,
    c.toll_usd,
    c.insurance_cost_usd,
    c.insurance_premium_delta_pct,
    c.days_delayed,
    c.extra_fuel_tonnes,
    c.reroute_penalty_usd,
    c.estimated_cargo_value_usd,
    c.total_asset_value_at_risk_usd,
    c.batch_id,
    c.source_system
FROM cln.cln_transit_risk c
JOIN dw.dim_date dd
    ON c.transit_date = dd.full_date
JOIN dw.dim_destination ddest
    ON c.destination_raw = ddest.destination_raw
JOIN dw.dim_commodity dcomm
    ON c.commodity_raw = dcomm.commodity_raw
JOIN dw.dim_vessel dv
    ON c.vessel_name = dv.vessel_name
JOIN dw.dim_escort_status de
    ON c.naval_escort_status = de.naval_escort_status
JOIN dw.dim_trade_context dtc
    ON c.trade_tier = dtc.trade_tier AND c.continent = dtc.continent;
