-- Materialized View di skema MART untuk tren transit harian chokepoint Selat Hormuz
--
-- Payload API (history) hanya berisi: date, nTotal, nTanker, nCargo.
-- Maka indikator turunan dihitung di mart ini dari n_total (aturan transformasi "rata-rata 7 hari"
-- dan "deviasi terhadap median pra-krisis" pada laporan):
--   ma7                        = rata-rata bergerak 7 hari dari n_total (baru terisi mulai hari ke-7)
--   pre_crisis_baseline_median = median n_total pada hari SEBELUM tanggal awal krisis
--   pct_of_pre_crisis_baseline = n_total / pre_crisis_baseline_median x 100
-- Bila suatu saat API mengirim nilai aslinya, nilai API tetap diutamakan (COALESCE).
-- Rincian tipe kapal kargo (n_container, dst) tidak ada di payload, jadi tetap NULL.
--
-- Tanggal awal krisis: laporan menyebut gangguan sejak awal Maret 2026. Ubah pada CTE params bila perlu.

DROP MATERIALIZED VIEW IF EXISTS mart.mv_hormuz_daily_transit_trend;

CREATE MATERIALIZED VIEW mart.mv_hormuz_daily_transit_trend AS
WITH params AS (
    SELECT DATE '2026-03-01' AS crisis_start            -- << SESUAIKAN
),
pre AS (
    SELECT (percentile_cont(0.5) WITHIN GROUP (ORDER BY f.n_total))::numeric AS median_n_total
    FROM dw.fact_hormuz_daily_transit f, params p
    WHERE f.transit_date < p.crisis_start
      AND f.n_total IS NOT NULL
),
roll AS (
    SELECT
        f.*,
        AVG(f.n_total) OVER w   AS avg7,
        COUNT(f.n_total) OVER w AS n7
    FROM dw.fact_hormuz_daily_transit f
    WINDOW w AS (ORDER BY f.transit_date ROWS BETWEEN 6 PRECEDING AND CURRENT ROW)
)
SELECT
    r.transit_date,
    dd.year_num,
    dd.quarter_num,
    dd.month_num,
    dd.month_name,
    dd.is_weekend,
    r.n_total,
    r.n_tanker,
    r.n_cargo,
    r.n_container,
    r.n_dry_bulk,
    r.n_general_cargo,
    r.n_roro,
    r.capacity,
    r.capacity_tanker,
    r.capacity_cargo,
    r.baseline_median,
    COALESCE(r.pre_crisis_baseline_median, ROUND(pre.median_n_total, 2)) AS pre_crisis_baseline_median,
    COALESCE(r.ma7, CASE WHEN r.n7 = 7 THEN ROUND(r.avg7::numeric, 2) END)         AS ma7,
    CASE
        WHEN NULLIF(COALESCE(r.pre_crisis_baseline_median, pre.median_n_total), 0) IS NOT NULL
        THEN ROUND(100.0 * r.n_total / COALESCE(r.pre_crisis_baseline_median, pre.median_n_total), 2)
        ELSE NULL
    END AS pct_of_pre_crisis_baseline,
    r.source_system
FROM roll r
JOIN dw.dim_date dd ON r.date_key = dd.date_key
CROSS JOIN pre
ORDER BY r.transit_date;

CREATE INDEX IF NOT EXISTS ix_mv_hormuz_daily_transit_trend_date
    ON mart.mv_hormuz_daily_transit_trend (transit_date);