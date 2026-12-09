-- Materialized Views di skema MART untuk aktivitas pelabuhan (2019 - 2024)

-- 1. Ringkasan tahunan & bulanan per pelabuhan (fokus memudahkan filter di Streamlit)
CREATE MATERIALIZED VIEW IF NOT EXISTS mart.mv_port_activity_monthly AS
SELECT
    dd.year_num,
    dd.month_num,
    dd.month_name,
    dp.portid,
    dp.portname,
    dp.country,
    dp.iso3,
    dp.destination_clean,
    dp.is_hormuz_mapped_port,
    SUM(fpa.portcalls_total)::BIGINT AS total_portcalls,
    SUM(fpa.portcalls_tanker)::BIGINT AS tanker_portcalls,
    SUM(fpa.portcalls_cargo)::BIGINT AS cargo_portcalls,
    SUM(fpa.portcalls_container)::BIGINT AS container_portcalls,
    ROUND(SUM(fpa.import_total), 2) AS total_import,
    ROUND(SUM(fpa.export_total), 2) AS total_export,
    ROUND(SUM(fpa.import_total + fpa.export_total), 2) AS total_trade_volume
FROM dw.fact_port_activity fpa
JOIN dw.dim_date dd
    ON fpa.date_key = dd.date_key
JOIN dw.dim_port dp
    ON fpa.port_sk = dp.port_sk
GROUP BY
    dd.year_num,
    dd.month_num,
    dd.month_name,
    dp.portid,
    dp.portname,
    dp.country,
    dp.iso3,
    dp.destination_clean,
    dp.is_hormuz_mapped_port;

-- 2. Ringkasan khusus pelabuhan yang terhubung ke destinasi transit Hormuz (map_destination_port)
CREATE MATERIALIZED VIEW IF NOT EXISTS mart.mv_hormuz_mapped_ports_summary AS
SELECT
    dp.destination_clean,
    dp.portid,
    dp.portname,
    dp.country,
    dp.iso3,
    MIN(dd.full_date) AS first_date,
    MAX(dd.full_date) AS last_date,
    SUM(fpa.portcalls_total)::BIGINT AS total_portcalls,
    SUM(fpa.portcalls_tanker)::BIGINT AS tanker_portcalls,
    SUM(fpa.portcalls_cargo)::BIGINT AS cargo_portcalls,
    ROUND(SUM(fpa.import_total), 2) AS total_import,
    ROUND(SUM(fpa.export_total), 2) AS total_export,
    ROUND(SUM(fpa.import_total + fpa.export_total), 2) AS total_trade_volume
FROM dw.fact_port_activity fpa
JOIN dw.dim_date dd
    ON fpa.date_key = dd.date_key
JOIN dw.dim_port dp
    ON fpa.port_sk = dp.port_sk
WHERE dp.is_hormuz_mapped_port = TRUE
GROUP BY
    dp.destination_clean,
    dp.portid,
    dp.portname,
    dp.country,
    dp.iso3
ORDER BY total_trade_volume DESC;
REFRESH MATERIALIZED VIEW mart.mv_port_activity_monthly;
REFRESH MATERIALIZED VIEW mart.mv_hormuz_mapped_ports_summary;
