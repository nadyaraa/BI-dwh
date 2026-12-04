-- DDL Staging untuk CSV Port Activity & Mapping Destinasi

CREATE TABLE IF NOT EXISTS stg.stg_map_destination_port (
    destination_raw     TEXT,
    destination_clean   TEXT,
    destination_type    TEXT,
    portid              TEXT,
    batch_id            TEXT NOT NULL,
    source_system       TEXT NOT NULL,
    extracted_at        TIMESTAMP NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS stg.stg_port_activity_raw (
    "date"                  TEXT,
    "year"                  TEXT,
    "month"                 TEXT,
    "day"                   TEXT,
    portid                  TEXT,
    portname                TEXT,
    country                 TEXT,
    "ISO3"                  TEXT,
    portcalls_container     TEXT,
    portcalls_dry_bulk      TEXT,
    portcalls_general_cargo TEXT,
    portcalls_roro          TEXT,
    portcalls_tanker        TEXT,
    portcalls_cargo         TEXT,
    portcalls               TEXT,
    import_container        TEXT,
    import_dry_bulk         TEXT,
    import_general_cargo    TEXT,
    import_roro             TEXT,
    import_tanker           TEXT,
    import_cargo            TEXT,
    "import"                TEXT,
    export_container        TEXT,
    export_dry_bulk         TEXT,
    export_general_cargo    TEXT,
    export_roro             TEXT,
    export_tanker           TEXT,
    export_cargo            TEXT,
    "export"                TEXT,
    "ObjectId"              TEXT,
    batch_id                TEXT NOT NULL,
    source_system           TEXT NOT NULL,
    extracted_at            TIMESTAMP NOT NULL DEFAULT now()
);