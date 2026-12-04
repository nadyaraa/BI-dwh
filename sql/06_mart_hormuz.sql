-- Materialized Views di skema MART untuk analisis risiko & biaya transit Selat Hormuz

-- 1. Ringkasan harian & tren biaya/penalti/kargo/risiko per status transit
CREATE MATERIALIZED VIEW IF NOT EXISTS mart.mv_hormuz_daily_risk_summary AS
SELECT
    dd.full_date AS transit_date,
    dd.year_num,
    dd.month_num,
    dd.month_name,
    ftr.transit_status,
    ftr.transit_status_group,
    ftr.is_rerouted,
    COUNT(*) AS total_transits,
    SUM(ftr.total_transit_cost_usd) AS total_transit_cost_usd,
    ROUND(AVG(ftr.total_transit_cost_usd), 2) AS avg_transit_cost_usd,
    SUM(ftr.reroute_penalty_usd) AS total_reroute_penalty_usd,
    ROUND(AVG(ftr.days_delayed), 2) AS avg_days_delayed,
    SUM(ftr.extra_fuel_tonnes) AS total_extra_fuel_tonnes,
    SUM(ftr.estimated_cargo_value_usd) AS total_cargo_value_usd,
    SUM(ftr.total_asset_value_at_risk_usd) AS total_asset_at_risk_usd
FROM dw.fact_transit_risk ftr
JOIN dw.dim_date dd ON ftr.date_key = dd.date_key
GROUP BY
    dd.full_date,
    dd.year_num,
    dd.month_num,
    dd.month_name,
    ftr.transit_status,
    ftr.transit_status_group,
    ftr.is_rerouted;

-- 2. Ringkasan berdasarkan Tujuan (Clean & Group) dan Komoditas
CREATE MATERIALIZED VIEW IF NOT EXISTS mart.mv_hormuz_destination_commodity_risk AS
SELECT
    ddest.destination_group,
    ddest.destination_clean,
    dcomm.commodity_group,
    dcomm.commodity_clean,
    ftr.transit_status_group,
    COUNT(*) AS total_transits,
    COUNT(*) FILTER (WHERE ftr.is_rerouted) AS rerouted_transits,
    ROUND(100.0 * COUNT(*) FILTER (WHERE ftr.is_rerouted) / COUNT(*), 2) AS reroute_rate_pct,
    SUM(ftr.total_transit_cost_usd) AS total_transit_cost_usd,
    SUM(ftr.reroute_penalty_usd) AS total_reroute_penalty_usd,
    ROUND(AVG(ftr.days_delayed), 2) AS avg_days_delayed,
    SUM(ftr.extra_fuel_tonnes) AS total_extra_fuel_tonnes,
    SUM(ftr.total_asset_value_at_risk_usd) AS total_asset_at_risk_usd
FROM dw.fact_transit_risk ftr
JOIN dw.dim_destination ddest ON ftr.destination_sk = ddest.destination_sk
JOIN dw.dim_commodity dcomm ON ftr.commodity_sk = dcomm.commodity_sk
GROUP BY
    ddest.destination_group,
    ddest.destination_clean,
    dcomm.commodity_group,
    dcomm.commodity_clean,
    ftr.transit_status_group;