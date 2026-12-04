-- DDL Skema DW untuk Hormuz Data Warehouse

CREATE TABLE IF NOT EXISTS dw.dim_date (
    date_key        INT PRIMARY KEY,          -- contoh: 20260301
    full_date       DATE NOT NULL UNIQUE,
    year_num        SMALLINT NOT NULL,
    quarter_num     SMALLINT NOT NULL,
    month_num       SMALLINT NOT NULL,
    month_name      VARCHAR(20) NOT NULL,
    day_of_month    SMALLINT NOT NULL,
    day_of_week     SMALLINT NOT NULL,        -- 0=Minggu .. 6=Sabtu (atau sesuai standar)
    day_name        VARCHAR(20) NOT NULL,
    is_weekend      BOOLEAN NOT NULL
);

CREATE TABLE IF NOT EXISTS dw.dim_destination (
    destination_sk      BIGSERIAL PRIMARY KEY,
    destination_raw     TEXT NOT NULL UNIQUE,
    destination_clean   TEXT NOT NULL,
    destination_group   TEXT NOT NULL         -- contoh: 'Named Port', 'Masked/Hidden', 'Generic/Global'
);

CREATE TABLE IF NOT EXISTS dw.dim_commodity (
    commodity_sk        BIGSERIAL PRIMARY KEY,
    commodity_raw       TEXT NOT NULL UNIQUE,
    commodity_clean     TEXT NOT NULL,
    commodity_group     TEXT NOT NULL         -- contoh: 'Energy/Tanker', 'Dry/Container', 'Other/Mixed'
);

CREATE TABLE IF NOT EXISTS dw.dim_vessel (
    vessel_sk           BIGSERIAL PRIMARY KEY,
    vessel_name         TEXT NOT NULL UNIQUE
);
-- Atribut kapal (bendera dan MMSI)
ALTER TABLE dw.dim_vessel
    ADD COLUMN IF NOT EXISTS mmsi TEXT,
    ADD COLUMN IF NOT EXISTS flag TEXT;

-- Dimensi baru: status pengawalan angkatan laut
CREATE TABLE IF NOT EXISTS dw.dim_escort_status (
    escort_sk            BIGSERIAL PRIMARY KEY,
    naval_escort_status  TEXT NOT NULL UNIQUE
);

-- Dimensi baru: konteks perdagangan (tier dan benua)
CREATE TABLE IF NOT EXISTS dw.dim_trade_context (
    trade_context_sk     BIGSERIAL PRIMARY KEY,
    trade_tier           TEXT NOT NULL,
    continent            TEXT NOT NULL,
    UNIQUE (trade_tier, continent)
);

CREATE TABLE IF NOT EXISTS dw.fact_transit_risk (
    transit_risk_sk                 BIGSERIAL PRIMARY KEY,
    date_key                        INT NOT NULL REFERENCES dw.dim_date(date_key),
    destination_sk                  BIGINT NOT NULL REFERENCES dw.dim_destination(destination_sk),
    commodity_sk                    BIGINT NOT NULL REFERENCES dw.dim_commodity(commodity_sk),
    vessel_sk                       BIGINT NOT NULL REFERENCES dw.dim_vessel(vessel_sk),
    transit_status                  TEXT NOT NULL,
    transit_status_group            TEXT NOT NULL,
    is_rerouted                     BOOLEAN NOT NULL,
    rerouted_raw                    TEXT NOT NULL,
    total_transit_cost_usd          NUMERIC(18, 2) NOT NULL DEFAULT 0,
    days_delayed                    INT NOT NULL DEFAULT 0,
    extra_fuel_tonnes               NUMERIC(18, 2) NOT NULL DEFAULT 0,
    reroute_penalty_usd             NUMERIC(18, 2) NOT NULL DEFAULT 0,
    estimated_cargo_value_usd       NUMERIC(18, 2) NOT NULL DEFAULT 0,
    total_asset_value_at_risk_usd   NUMERIC(18, 2) NOT NULL DEFAULT 0,
    batch_id                        TEXT NOT NULL,
    source_system                   TEXT NOT NULL,
    created_at                      TIMESTAMP NOT NULL DEFAULT now()
);

-- Ukuran dan kunci dimensi baru pada fakta (komponen biaya, asuransi, pengawalan, konteks perdagangan)
ALTER TABLE dw.fact_transit_risk
    ADD COLUMN IF NOT EXISTS toll_usd                     NUMERIC(18, 2) NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS insurance_cost_usd           NUMERIC(18, 2) NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS insurance_premium_delta_pct  NUMERIC(9, 2),
    ADD COLUMN IF NOT EXISTS escort_sk                    BIGINT REFERENCES dw.dim_escort_status(escort_sk),
    ADD COLUMN IF NOT EXISTS trade_context_sk             BIGINT REFERENCES dw.dim_trade_context(trade_context_sk);

CREATE INDEX IF NOT EXISTS idx_fact_transit_risk_date_key
    ON dw.fact_transit_risk(date_key);
CREATE INDEX IF NOT EXISTS idx_fact_transit_risk_dest_sk
    ON dw.fact_transit_risk(destination_sk);
CREATE INDEX IF NOT EXISTS idx_fact_transit_risk_comm_sk
    ON dw.fact_transit_risk(commodity_sk);
CREATE INDEX IF NOT EXISTS idx_fact_transit_risk_vessel_sk
    ON dw.fact_transit_risk(vessel_sk);
CREATE INDEX IF NOT EXISTS idx_fact_transit_risk_escort_sk
    ON dw.fact_transit_risk(escort_sk);
CREATE INDEX IF NOT EXISTS idx_fact_transit_risk_trade_ctx_sk
    ON dw.fact_transit_risk(trade_context_sk);

-- Fakta harian chokepoint Selat Hormuz (untuk data API / riwayat harian)
CREATE TABLE IF NOT EXISTS dw.fact_hormuz_daily_transit (
    hormuz_daily_sk             BIGSERIAL PRIMARY KEY,
    date_key                    INT NOT NULL UNIQUE REFERENCES dw.dim_date(date_key),
    transit_date                DATE NOT NULL UNIQUE,
    n_total                     INT,
    n_tanker                    INT,
    n_cargo                     INT,
    n_container                 INT,
    n_dry_bulk                  INT,
    n_general_cargo             INT,
    n_roro                      INT,
    capacity                    NUMERIC(18, 2),
    capacity_tanker             NUMERIC(18, 2),
    capacity_cargo              NUMERIC(18, 2),
    baseline_median             NUMERIC(18, 2),
    pre_crisis_baseline_median  NUMERIC(18, 2),
    ma7                         NUMERIC(18, 2),
    source_system               TEXT NOT NULL DEFAULT 'straits_live_api',
    created_at                  TIMESTAMP NOT NULL DEFAULT now()
);
