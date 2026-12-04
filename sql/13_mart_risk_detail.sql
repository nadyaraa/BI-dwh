-- =====================================================================
-- BI-DW-001 | sql/13_mart_risk_detail.sql
-- Jalankan SETELAH 05_load_dw_hormuz.sql dan 06_mart_hormuz.sql.
-- mart.mv_hormuz_risk_detail = isi mv_hormuz_daily_risk_summary
--   + commodity_clean, destination_clean
--   + komponen biaya (tol, asuransi) dan kenaikan premi
--   + status pengawalan, bendera, tier, benua
-- Kolom lama tidak berubah, jadi dashboard versi lama tetap jalan.
--
-- Terminal (PowerShell, folder BI-dwh):
--   Get-Content sql/13_mart_risk_detail.sql | docker exec -i postgres_dwh psql -U postgres -d hormuz_dwh
-- =====================================================================

DROP MATERIALIZED VIEW IF EXISTS mart.mv_hormuz_risk_detail;

CREATE MATERIALIZED VIEW mart.mv_hormuz_risk_detail AS
SELECT
    dd.full_date                         AS transit_date,
    dd.year_num,
    dd.month_num,
    dd.month_name,
    ftr.transit_status,
    ftr.transit_status_group,
    ftr.is_rerouted,
    COALESCE(ddest.destination_clean, 'Tidak diketahui') AS destination_clean,
    COALESCE(dcomm.commodity_clean,   'Tidak diketahui') AS commodity_clean,
    COALESCE(de.naval_escort_status,  'Tidak diketahui') AS naval_escort_status,
    COALESCE(dv.flag,                 'Tidak diketahui') AS flag,
    COALESCE(dtc.trade_tier,          'Tidak diketahui') AS trade_tier,
    COALESCE(dtc.continent,           'Tidak diketahui') AS continent,
    COUNT(*)                                       AS total_transits,
    SUM(ftr.total_transit_cost_usd)                AS total_transit_cost_usd,
    ROUND(AVG(ftr.total_transit_cost_usd), 2)      AS avg_transit_cost_usd,
    SUM(ftr.toll_usd)                              AS total_toll_usd,
    SUM(ftr.insurance_cost_usd)                    AS total_insurance_cost_usd,
    ROUND(AVG(ftr.insurance_premium_delta_pct), 2) AS avg_premium_delta_pct,
    SUM(ftr.reroute_penalty_usd)                   AS total_reroute_penalty_usd,
    ROUND(AVG(ftr.days_delayed), 2)                AS avg_days_delayed,
    SUM(ftr.extra_fuel_tonnes)                     AS total_extra_fuel_tonnes,
    SUM(ftr.estimated_cargo_value_usd)             AS total_cargo_value_usd,
    SUM(ftr.total_asset_value_at_risk_usd)         AS total_asset_at_risk_usd
FROM dw.fact_transit_risk ftr
JOIN dw.dim_date dd                ON ftr.date_key = dd.date_key
LEFT JOIN dw.dim_destination ddest ON ftr.destination_sk = ddest.destination_sk
LEFT JOIN dw.dim_commodity   dcomm ON ftr.commodity_sk   = dcomm.commodity_sk
LEFT JOIN dw.dim_vessel      dv    ON ftr.vessel_sk      = dv.vessel_sk
LEFT JOIN dw.dim_escort_status de  ON ftr.escort_sk      = de.escort_sk
LEFT JOIN dw.dim_trade_context dtc ON ftr.trade_context_sk = dtc.trade_context_sk
GROUP BY
    dd.full_date, dd.year_num, dd.month_num, dd.month_name,
    ftr.transit_status, ftr.transit_status_group, ftr.is_rerouted,
    COALESCE(ddest.destination_clean, 'Tidak diketahui'),
    COALESCE(dcomm.commodity_clean,   'Tidak diketahui'),
    COALESCE(de.naval_escort_status,  'Tidak diketahui'),
    COALESCE(dv.flag,                 'Tidak diketahui'),
    COALESCE(dtc.trade_tier,          'Tidak diketahui'),
    COALESCE(dtc.continent,           'Tidak diketahui');

CREATE INDEX IF NOT EXISTS ix_mv_hormuz_risk_detail_date
    ON mart.mv_hormuz_risk_detail (transit_date);

-- Validasi: selisih harus 0 pada ketiga baris.
SELECT 'jumlah transit' AS cek,
       (SELECT SUM(total_transits)          FROM mart.mv_hormuz_daily_risk_summary) AS mart_lama,
       (SELECT SUM(total_transits)          FROM mart.mv_hormuz_risk_detail)        AS mart_baru
UNION ALL
SELECT 'total biaya transit',
       (SELECT SUM(total_transit_cost_usd)  FROM mart.mv_hormuz_daily_risk_summary),
       (SELECT SUM(total_transit_cost_usd)  FROM mart.mv_hormuz_risk_detail)
UNION ALL
SELECT 'total aset berisiko',
       (SELECT SUM(total_asset_at_risk_usd) FROM mart.mv_hormuz_daily_risk_summary),
       (SELECT SUM(total_asset_at_risk_usd) FROM mart.mv_hormuz_risk_detail);
