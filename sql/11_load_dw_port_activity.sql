-- Load data CLN Port Activity & Mapping ke DW

-- 1. Lengkapi dw.dim_date untuk seluruh tanggal aktivitas pelabuhan (2019 - 2024)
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
    TO_CHAR(activity_date, 'YYYYMMDD')::INT AS date_key,
    activity_date AS full_date,
    EXTRACT(YEAR FROM activity_date)::SMALLINT AS year_num,
    EXTRACT(QUARTER FROM activity_date)::SMALLINT AS quarter_num,
    EXTRACT(MONTH FROM activity_date)::SMALLINT AS month_num,
    TRIM(TO_CHAR(activity_date, 'Month')) AS month_name,
    EXTRACT(DAY FROM activity_date)::SMALLINT AS day_of_month,
    EXTRACT(DOW FROM activity_date)::SMALLINT AS day_of_week,
    TRIM(TO_CHAR(activity_date, 'Day')) AS day_name,
    CASE
        WHEN EXTRACT(DOW FROM activity_date) IN (0, 6) THEN TRUE
        ELSE FALSE
    END AS is_weekend
FROM cln.cln_port_activity
ON CONFLICT (date_key) DO NOTHING;

-- 2. Buat & isi dw.dim_port (termasuk info mapping destinasi jika portid cocok)
CREATE TABLE IF NOT EXISTS dw.dim_port (
    port_sk             BIGSERIAL PRIMARY KEY,
    portid              TEXT NOT NULL UNIQUE,
    portname            TEXT NOT NULL,
    country             TEXT NOT NULL,
    iso3                TEXT NOT NULL,
    destination_clean   TEXT,
    destination_type    TEXT,
    is_hormuz_mapped_port BOOLEAN NOT NULL DEFAULT FALSE,
    updated_at          TIMESTAMP NOT NULL DEFAULT now()
);

INSERT INTO dw.dim_port (
    portid,
    portname,
    country,
    iso3,
    destination_clean,
    destination_type,
    is_hormuz_mapped_port
)
SELECT DISTINCT ON (p.portid)
    p.portid,
    p.portname,
    p.country,
    p.iso3,
    m.destination_clean,
    m.destination_type,
    CASE WHEN m.portid IS NOT NULL THEN TRUE ELSE FALSE END AS is_hormuz_mapped_port
FROM cln.cln_port_activity p
LEFT JOIN cln.cln_map_destination_port m
    ON p.portid = m.portid
ORDER BY p.portid, p.activity_date DESC
ON CONFLICT (portid) DO UPDATE
SET
    portname                = EXCLUDED.portname,
    country                 = EXCLUDED.country,
    iso3                    = EXCLUDED.iso3,
    destination_clean       = EXCLUDED.destination_clean,
    destination_type        = EXCLUDED.destination_type,
    is_hormuz_mapped_port   = EXCLUDED.is_hormuz_mapped_port,
    updated_at              = now();

-- 3. Buat & isi dw.fact_port_activity
CREATE TABLE IF NOT EXISTS dw.fact_port_activity (
    fact_port_sk            BIGSERIAL PRIMARY KEY,
    date_key                INT NOT NULL REFERENCES dw.dim_date(date_key),
    port_sk                 BIGINT NOT NULL REFERENCES dw.dim_port(port_sk),
    portcalls_container     INT NOT NULL DEFAULT 0,
    portcalls_dry_bulk      INT NOT NULL DEFAULT 0,
    portcalls_general_cargo INT NOT NULL DEFAULT 0,
    portcalls_roro          INT NOT NULL DEFAULT 0,
    portcalls_tanker        INT NOT NULL DEFAULT 0,
    portcalls_cargo         INT NOT NULL DEFAULT 0,
    portcalls_total         INT NOT NULL DEFAULT 0,
    import_container        NUMERIC(18, 4) NOT NULL DEFAULT 0,
    import_dry_bulk         NUMERIC(18, 4) NOT NULL DEFAULT 0,
    import_general_cargo    NUMERIC(18, 4) NOT NULL DEFAULT 0,
    import_roro             NUMERIC(18, 4) NOT NULL DEFAULT 0,
    import_tanker           NUMERIC(18, 4) NOT NULL DEFAULT 0,
    import_cargo            NUMERIC(18, 4) NOT NULL DEFAULT 0,
    import_total            NUMERIC(18, 4) NOT NULL DEFAULT 0,
    export_container        NUMERIC(18, 4) NOT NULL DEFAULT 0,
    export_dry_bulk         NUMERIC(18, 4) NOT NULL DEFAULT 0,
    export_general_cargo    NUMERIC(18, 4) NOT NULL DEFAULT 0,
    export_roro             NUMERIC(18, 4) NOT NULL DEFAULT 0,
    export_tanker           NUMERIC(18, 4) NOT NULL DEFAULT 0,
    export_cargo            NUMERIC(18, 4) NOT NULL DEFAULT 0,
    export_total            NUMERIC(18, 4) NOT NULL DEFAULT 0,
    object_id               BIGINT,
    batch_id                TEXT NOT NULL,
    source_system           TEXT NOT NULL
);

TRUNCATE TABLE dw.fact_port_activity;

INSERT INTO dw.fact_port_activity (
    date_key,
    port_sk,
    portcalls_container,
    portcalls_dry_bulk,
    portcalls_general_cargo,
    portcalls_roro,
    portcalls_tanker,
    portcalls_cargo,
    portcalls_total,
    import_container,
    import_dry_bulk,
    import_general_cargo,
    import_roro,
    import_tanker,
    import_cargo,
    import_total,
    export_container,
    export_dry_bulk,
    export_general_cargo,
    export_roro,
    export_tanker,
    export_cargo,
    export_total,
    object_id,
    batch_id,
    source_system
)
SELECT
    dd.date_key,
    dp.port_sk,
    c.portcalls_container,
    c.portcalls_dry_bulk,
    c.portcalls_general_cargo,
    c.portcalls_roro,
    c.portcalls_tanker,
    c.portcalls_cargo,
    c.portcalls_total,
    c.import_container,
    c.import_dry_bulk,
    c.import_general_cargo,
    c.import_roro,
    c.import_tanker,
    c.import_cargo,
    c.import_total,
    c.export_container,
    c.export_dry_bulk,
    c.export_general_cargo,
    c.export_roro,
    c.export_tanker,
    c.export_cargo,
    c.export_total,
    c.object_id,
    c.batch_id,
    c.source_system
FROM cln.cln_port_activity c
JOIN dw.dim_date dd
    ON c.activity_date = dd.full_date
JOIN dw.dim_port dp
    ON c.portid = dp.portid;