-- Salin objek yang dibaca dashboard menjadi tabel biasa (tanpa materialized view),
-- supaya bisa dipindah ke database hosting tanpa tabel dw yang besar.
-- Jalankan di database lokal:
--   Get-Content export_pub.sql | docker exec -i postgres_dwh psql -U postgres -d hormuz_dwh
DROP SCHEMA IF EXISTS pub_mart CASCADE;
DROP SCHEMA IF EXISTS pub_stg  CASCADE;
DROP SCHEMA IF EXISTS pub_cln  CASCADE;
CREATE SCHEMA pub_mart;
CREATE SCHEMA pub_stg;
CREATE SCHEMA pub_cln;

CREATE TABLE pub_mart.mv_hormuz_daily_risk_summary         AS SELECT * FROM mart.mv_hormuz_daily_risk_summary;
CREATE TABLE pub_mart.mv_hormuz_daily_transit_trend        AS SELECT * FROM mart.mv_hormuz_daily_transit_trend;
CREATE TABLE pub_mart.mv_hormuz_destination_commodity_risk AS SELECT * FROM mart.mv_hormuz_destination_commodity_risk;
CREATE TABLE pub_mart.mv_hormuz_mapped_ports_summary       AS SELECT * FROM mart.mv_hormuz_mapped_ports_summary;
CREATE TABLE pub_mart.mv_hormuz_risk_detail                AS SELECT * FROM mart.mv_hormuz_risk_detail;
CREATE TABLE pub_mart.mv_port_activity_monthly             AS SELECT * FROM mart.mv_port_activity_monthly;

CREATE TABLE pub_stg.etl_log                 AS SELECT * FROM stg.etl_log;
CREATE TABLE pub_stg.stg_transit_risk_raw    AS SELECT * FROM stg.stg_transit_risk_raw;
CREATE TABLE pub_cln.cln_map_destination_port AS SELECT * FROM cln.cln_map_destination_port;

SELECT 'pub_mart' AS skema, count(*) AS tabel FROM information_schema.tables WHERE table_schema = 'pub_mart'
UNION ALL SELECT 'pub_stg', count(*) FROM information_schema.tables WHERE table_schema = 'pub_stg'
UNION ALL SELECT 'pub_cln', count(*) FROM information_schema.tables WHERE table_schema = 'pub_cln';