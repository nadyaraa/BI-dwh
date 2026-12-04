-- DDL & Transformasi STG -> CLN untuk Port Activity & Mapping Destinasi

CREATE TABLE IF NOT EXISTS cln.cln_map_destination_port (
    destination_raw     TEXT NOT NULL,
    destination_clean   TEXT NOT NULL,
    destination_type    TEXT NOT NULL,
    portid              TEXT NOT NULL,
    batch_id            TEXT NOT NULL,
    source_system       TEXT NOT NULL,
    cleaned_at          TIMESTAMP NOT NULL DEFAULT now()
);

TRUNCATE TABLE cln.cln_map_destination_port;

INSERT INTO cln.cln_map_destination_port (
    destination_raw,
    destination_clean,
    destination_type,
    portid,
    batch_id,
    source_system
)
SELECT DISTINCT
    TRIM(destination_raw),
    TRIM(destination_clean),
    TRIM(destination_type),
    TRIM(portid),
    batch_id,
    source_system
FROM stg.stg_map_destination_port
WHERE NULLIF(TRIM(destination_raw), '') IS NOT NULL
  AND NULLIF(TRIM(portid), '') IS NOT NULL;


CREATE TABLE IF NOT EXISTS cln.cln_port_activity (
    activity_date           DATE NOT NULL,
    year_num                SMALLINT NOT NULL,
    month_num               SMALLINT NOT NULL,
    day_num                 SMALLINT NOT NULL,
    portid                  TEXT NOT NULL,
    portname                TEXT NOT NULL,
    country                 TEXT NOT NULL,
    iso3                    TEXT NOT NULL,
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
    source_system           TEXT NOT NULL,
    cleaned_at              TIMESTAMP NOT NULL DEFAULT now()
);

TRUNCATE TABLE cln.cln_port_activity;

INSERT INTO cln.cln_port_activity (
    activity_date,
    year_num,
    month_num,
    day_num,
    portid,
    portname,
    country,
    iso3,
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
    NULLIF(TRIM("date"), '')::TIMESTAMPTZ::DATE AS activity_date,
    COALESCE(NULLIF(TRIM("year"), '')::SMALLINT, EXTRACT(YEAR FROM NULLIF(TRIM("date"), '')::TIMESTAMPTZ::DATE)::SMALLINT) AS year_num,
    COALESCE(NULLIF(TRIM("month"), '')::SMALLINT, EXTRACT(MONTH FROM NULLIF(TRIM("date"), '')::TIMESTAMPTZ::DATE)::SMALLINT) AS month_num,
    COALESCE(NULLIF(TRIM("day"), '')::SMALLINT, EXTRACT(DAY FROM NULLIF(TRIM("date"), '')::TIMESTAMPTZ::DATE)::SMALLINT) AS day_num,
    TRIM(portid) AS portid,
    COALESCE(NULLIF(TRIM(portname), ''), 'Unknown Port') AS portname,
    COALESCE(NULLIF(TRIM(country), ''), 'Unknown') AS country,
    UPPER(COALESCE(NULLIF(TRIM("ISO3"), ''), 'UNK')) AS iso3,
    COALESCE(NULLIF(TRIM(portcalls_container), '')::NUMERIC::INT, 0),
    COALESCE(NULLIF(TRIM(portcalls_dry_bulk), '')::NUMERIC::INT, 0),
    COALESCE(NULLIF(TRIM(portcalls_general_cargo), '')::NUMERIC::INT, 0),
    COALESCE(NULLIF(TRIM(portcalls_roro), '')::NUMERIC::INT, 0),
    COALESCE(NULLIF(TRIM(portcalls_tanker), '')::NUMERIC::INT, 0),
    COALESCE(NULLIF(TRIM(portcalls_cargo), '')::NUMERIC::INT, 0),
    COALESCE(NULLIF(TRIM(portcalls), '')::NUMERIC::INT, 0),
    COALESCE(NULLIF(TRIM(import_container), '')::NUMERIC(18, 4), 0),
    COALESCE(NULLIF(TRIM(import_dry_bulk), '')::NUMERIC(18, 4), 0),
    COALESCE(NULLIF(TRIM(import_general_cargo), '')::NUMERIC(18, 4), 0),
    COALESCE(NULLIF(TRIM(import_roro), '')::NUMERIC(18, 4), 0),
    COALESCE(NULLIF(TRIM(import_tanker), '')::NUMERIC(18, 4), 0),
    COALESCE(NULLIF(TRIM(import_cargo), '')::NUMERIC(18, 4), 0),
    COALESCE(NULLIF(TRIM("import"), '')::NUMERIC(18, 4), 0),
    COALESCE(NULLIF(TRIM(export_container), '')::NUMERIC(18, 4), 0),
    COALESCE(NULLIF(TRIM(export_dry_bulk), '')::NUMERIC(18, 4), 0),
    COALESCE(NULLIF(TRIM(export_general_cargo), '')::NUMERIC(18, 4), 0),
    COALESCE(NULLIF(TRIM(export_roro), '')::NUMERIC(18, 4), 0),
    COALESCE(NULLIF(TRIM(export_tanker), '')::NUMERIC(18, 4), 0),
    COALESCE(NULLIF(TRIM(export_cargo), '')::NUMERIC(18, 4), 0),
    COALESCE(NULLIF(TRIM("export"), '')::NUMERIC(18, 4), 0),
    NULLIF(TRIM("ObjectId"), '')::NUMERIC::BIGINT,
    batch_id,
    source_system
FROM stg.stg_port_activity_raw
WHERE NULLIF(TRIM("date"), '') IS NOT NULL
  AND NULLIF(TRIM(portid), '') IS NOT NULL;