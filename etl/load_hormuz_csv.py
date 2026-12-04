import os
import sys
import uuid

import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import create_engine, text

load_dotenv()

CSV_PATH = "data/hormuz_trade_tier_continental_2026.csv"
STAGE = "extract_transit_risk"

COLS = [
    "date", "vessel_name", "transit_status", "rerouted", "commodity", "destination",
    "total_transit_cost_usd", "days_delayed", "extra_fuel_tonnes",
    "reroute_penalty_usd", "estimated_cargo_value_usd", "total_asset_value_at_risk_usd",
    "mmsi", "flag", "trade_tier", "toll_usd", "insurance_premium_delta_pct",
    "insurance_cost_usd", "naval_escort_status", "continent",
]

engine = create_engine(
    f"postgresql://{os.getenv('DB_USER')}:{os.getenv('DB_PASSWORD')}"
    f"@{os.getenv('DB_HOST', 'localhost')}:{os.getenv('DB_PORT', '5433')}/{os.getenv('DB_NAME')}"
)
batch_id = uuid.uuid4().hex[:12]


def ensure_log_table():
    with engine.begin() as c:
        c.execute(text("""
            CREATE TABLE IF NOT EXISTS stg.etl_log (
              log_id     BIGSERIAL PRIMARY KEY,
              batch_id   TEXT NOT NULL,
              stage      TEXT NOT NULL,
              status     TEXT NOT NULL,
              rows_in    INT,
              rows_out   INT,
              logged_at  TIMESTAMP NOT NULL DEFAULT now()
            );
        """))
        c.execute(text("ALTER TABLE stg.etl_log ADD COLUMN IF NOT EXISTS message TEXT"))


def write_log(status, rows_in=None, rows_out=None, message=None):
    with engine.begin() as c:
        c.execute(
            text("""
                INSERT INTO stg.etl_log (batch_id, stage, status, rows_in, rows_out, message)
                VALUES (:b, :s, :st, :ri, :ro, :m)
            """),
            dict(b=batch_id, s=STAGE, st=status, ri=rows_in, ro=rows_out, m=message),
        )


def read_csv():
    if not os.path.exists(CSV_PATH):
        raise FileNotFoundError(f"Berkas sumber tidak ditemukan: {CSV_PATH}")
    header = pd.read_csv(CSV_PATH, nrows=0).columns
    missing = [c for c in COLS if c not in header]
    if missing:
        raise ValueError(f"Kolom tidak ada di CSV: {', '.join(missing)}")
    df = pd.read_csv(CSV_PATH, usecols=COLS, dtype=str)
    if df.empty:
        raise ValueError("CSV tidak berisi baris data")
    df["batch_id"] = batch_id
    df["source_system"] = "kaggle_great_decoupling"
    return df


def load_staging(df):
    # Satu transaksi: bila pemuatan gagal, isi staging sebelumnya tetap utuh.
    with engine.begin() as c:
        c.execute(text("TRUNCATE stg.stg_transit_risk_raw"))
        df.to_sql("stg_transit_risk_raw", c, schema="stg", if_exists="append", index=False, chunksize=1000)


def main():
    try:
        ensure_log_table()
    except Exception as e:
        print(f"GAGAL: database tidak dapat diakses ({type(e).__name__}: {e})", file=sys.stderr)
        return 1
    try:
        df = read_csv()
        load_staging(df)
        write_log("OK", len(df), len(df))
        print("batch:", batch_id, "| baris:", len(df))
        return 0
    except Exception as e:
        pesan = f"{type(e).__name__}: {e}"
        print("GAGAL:", pesan, file=sys.stderr)
        try:
            write_log("FAILED", message=pesan[:500])
        except Exception:
            print("Catatan kegagalan juga tidak dapat ditulis ke stg.etl_log.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())