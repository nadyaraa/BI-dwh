SELECT destination, COUNT(*) n,
       ROUND(100.0*COUNT(*)/SUM(COUNT(*)) OVER (),1) pct
FROM stg.stg_transit_risk_raw GROUP BY destination ORDER BY n DESC;

SELECT
  COUNT(*) FILTER (WHERE "date" IS NULL OR "date"='')                      AS date_kosong,
  COUNT(*) FILTER (WHERE vessel_name IS NULL OR vessel_name='')            AS vessel_kosong,
  COUNT(*) FILTER (WHERE total_transit_cost_usd IS NULL
                      OR total_transit_cost_usd='')                        AS biaya_kosong
FROM stg.stg_transit_risk_raw;

SELECT COUNT(*) FROM stg.stg_transit_risk_raw
WHERE total_transit_cost_usd ~ '^-' OR days_delayed ~ '^-'
   OR reroute_penalty_usd ~ '^-' OR estimated_cargo_value_usd ~ '^-';

SELECT rerouted,
       COUNT(*) n,
       COUNT(*) FILTER (WHERE NULLIF(reroute_penalty_usd,'')::numeric > 0) penalti_positif
FROM stg.stg_transit_risk_raw GROUP BY rerouted;

SELECT transit_status, COUNT(*) FROM stg.stg_transit_risk_raw GROUP BY 1 ORDER BY 2 DESC;
SELECT commodity,      COUNT(*) FROM stg.stg_transit_risk_raw GROUP BY 1 ORDER BY 2 DESC;

SELECT COUNT(*) FROM (
  SELECT 1 FROM stg.stg_transit_risk_raw
  GROUP BY "date", vessel_name, transit_status, destination, total_transit_cost_usd
  HAVING COUNT(*) > 1) d;

SELECT
  MIN(NULLIF(total_transit_cost_usd,'')::numeric) AS biaya_min,
  MAX(NULLIF(total_transit_cost_usd,'')::numeric) AS biaya_max,
  MAX(NULLIF(days_delayed,'')::numeric)           AS delay_max,
  COUNT(*) FILTER (WHERE NULLIF(total_transit_cost_usd,'')::numeric
                       < NULLIF(reroute_penalty_usd,'')::numeric) AS biaya_lebih_kecil_dari_penalti
FROM stg.stg_transit_risk_raw;