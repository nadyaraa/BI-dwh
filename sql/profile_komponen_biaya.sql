-- Profiling kolom tambahan (jalankan setelah load_hormuz_csv.py dan 04_clean_hormuz.sql)

-- 1. Nilai pengawalan, tier, benua: apa saja kategorinya
SELECT naval_escort_status, COUNT(*) n FROM stg.stg_transit_risk_raw GROUP BY 1 ORDER BY 2 DESC;
SELECT trade_tier, COUNT(*) n FROM stg.stg_transit_risk_raw GROUP BY 1 ORDER BY 2 DESC;
SELECT continent, COUNT(*) n FROM stg.stg_transit_risk_raw GROUP BY 1 ORDER BY 2 DESC;
SELECT COUNT(DISTINCT flag) AS jumlah_bendera FROM stg.stg_transit_risk_raw;

-- 2. Kolom numerik: kosong, negatif, rentang (premi: pastikan satuannya persen, bukan pecahan)
SELECT
  COUNT(*) FILTER (WHERE NULLIF(TRIM(toll_usd),'') IS NULL)                     AS toll_kosong,
  COUNT(*) FILTER (WHERE NULLIF(TRIM(insurance_cost_usd),'') IS NULL)           AS asuransi_kosong,
  COUNT(*) FILTER (WHERE NULLIF(TRIM(insurance_premium_delta_pct),'') IS NULL)  AS premi_kosong,
  COUNT(*) FILTER (WHERE toll_usd ~ '^-' OR insurance_cost_usd ~ '^-')          AS negatif,
  MIN(NULLIF(TRIM(insurance_premium_delta_pct),'')::numeric)                    AS premi_min,
  MAX(NULLIF(TRIM(insurance_premium_delta_pct),'')::numeric)                    AS premi_max
FROM stg.stg_transit_risk_raw;

-- 3. Apakah tol + asuransi + penalti melebihi total biaya? (menentukan apakah "Lainnya" bisa ditampilkan)
SELECT
  COUNT(*)                                                        AS baris,
  COUNT(*) FILTER (WHERE toll_usd + insurance_cost_usd + reroute_penalty_usd > total_transit_cost_usd) AS komponen_melebihi_total,
  ROUND(SUM(total_transit_cost_usd - toll_usd - insurance_cost_usd - reroute_penalty_usd), 0)          AS sisa_lainnya
FROM cln.cln_transit_risk;
