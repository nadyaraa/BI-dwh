-- Load riwayat harian API (stg.stg_hormuz_transits_raw) ke dw.dim_date & dw.fact_hormuz_daily_transit

-- 1. Lengkapi dw.dim_date untuk seluruh tanggal pada payload API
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
    TO_CHAR((payload->>'date')::DATE, 'YYYYMMDD')::INT AS date_key,
    (payload->>'date')::DATE AS full_date,
    EXTRACT(YEAR FROM (payload->>'date')::DATE)::SMALLINT AS year_num,
    EXTRACT(QUARTER FROM (payload->>'date')::DATE)::SMALLINT AS quarter_num,
    EXTRACT(MONTH FROM (payload->>'date')::DATE)::SMALLINT AS month_num,
    TRIM(TO_CHAR((payload->>'date')::DATE, 'Month')) AS month_name,
    EXTRACT(DAY FROM (payload->>'date')::DATE)::SMALLINT AS day_of_month,
    EXTRACT(DOW FROM (payload->>'date')::DATE)::SMALLINT AS day_of_week,
    TRIM(TO_CHAR((payload->>'date')::DATE, 'Day')) AS day_name,
    CASE
        WHEN EXTRACT(DOW FROM (payload->>'date')::DATE) IN (0, 6) THEN TRUE
        ELSE FALSE
    END AS is_weekend
FROM stg.stg_hormuz_transits_raw
WHERE NULLIF(TRIM(payload->>'date'), '') IS NOT NULL
ON CONFLICT (date_key) DO NOTHING;

-- 2. Isi / perbarui dw.fact_hormuz_daily_transit
INSERT INTO dw.fact_hormuz_daily_transit (
    date_key,
    transit_date,
    n_total,
    n_tanker,
    n_cargo,
    n_container,
    n_dry_bulk,
    n_general_cargo,
    n_roro,
    capacity,
    capacity_tanker,
    capacity_cargo,
    baseline_median,
    pre_crisis_baseline_median,
    ma7,
    source_system
)
SELECT DISTINCT ON ((payload->>'date')::DATE)
    TO_CHAR((payload->>'date')::DATE, 'YYYYMMDD')::INT AS date_key,
    (payload->>'date')::DATE AS transit_date,
    NULLIF(payload->>'nTotal', '')::INT AS n_total,
    NULLIF(payload->>'nTanker', '')::INT AS n_tanker,
    NULLIF(payload->>'nCargo', '')::INT AS n_cargo,
    NULLIF(payload->>'nContainer', '')::INT AS n_container,
    NULLIF(payload->>'nDryBulk', '')::INT AS n_dry_bulk,
    NULLIF(payload->>'nGeneralCargo', '')::INT AS n_general_cargo,
    NULLIF(payload->>'nRoro', '')::INT AS n_roro,
    NULLIF(payload->>'capacity', '')::NUMERIC(18, 2) AS capacity,
    NULLIF(payload->>'capacityTanker', '')::NUMERIC(18, 2) AS capacity_tanker,
    NULLIF(payload->>'capacityCargo', '')::NUMERIC(18, 2) AS capacity_cargo,
    NULLIF(payload->>'baselineMedian', '')::NUMERIC(18, 2) AS baseline_median,
    NULLIF(payload->>'preCrisisBaselineMedian', '')::NUMERIC(18, 2) AS pre_crisis_baseline_median,
    NULLIF(payload->>'ma7', '')::NUMERIC(18, 2) AS ma7,
    COALESCE(NULLIF(TRIM(source_system), ''), 'straits_live_api') AS source_system
FROM stg.stg_hormuz_transits_raw
WHERE NULLIF(TRIM(payload->>'date'), '') IS NOT NULL
ORDER BY (payload->>'date')::DATE, raw_id DESC
ON CONFLICT (transit_date) DO UPDATE
SET
    date_key                    = EXCLUDED.date_key,
    n_total                     = EXCLUDED.n_total,
    n_tanker                    = EXCLUDED.n_tanker,
    n_cargo                     = EXCLUDED.n_cargo,
    n_container                 = EXCLUDED.n_container,
    n_dry_bulk                  = EXCLUDED.n_dry_bulk,
    n_general_cargo             = EXCLUDED.n_general_cargo,
    n_roro                      = EXCLUDED.n_roro,
    capacity                    = EXCLUDED.capacity,
    capacity_tanker             = EXCLUDED.capacity_tanker,
    capacity_cargo              = EXCLUDED.capacity_cargo,
    baseline_median             = EXCLUDED.baseline_median,
    pre_crisis_baseline_median  = EXCLUDED.pre_crisis_baseline_median,
    ma7                         = EXCLUDED.ma7,
    source_system               = EXCLUDED.source_system;