import json
import os
import sys
import urllib.error
import urllib.request
import uuid

from dotenv import load_dotenv
from sqlalchemy import text
from db import get_engine

load_dotenv()

URL = "https://straits.live/api/v1/transits?history=1&limit=365"
STAGE = "extract_hormuz_api"
LIST_KEYS = ("history", "series", "data", "items", "transits")

engine = get_engine()
batch_id = uuid.uuid4().hex[:12]


def write_log(status, rows=None, message=None):
    with engine.begin() as conn:
        conn.execute(text("ALTER TABLE stg.etl_log ADD COLUMN IF NOT EXISTS message TEXT"))
        conn.execute(
            text("""
                INSERT INTO stg.etl_log (batch_id, stage, status, rows_in, rows_out, message)
                VALUES (:b, :s, :st, :n, :n, :m)
            """),
            {"b": batch_id, "s": STAGE, "st": status, "n": rows, "m": message},
        )


def fetch():
    req = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        raw_text = resp.read().decode("utf-8")
        return resp.getcode(), raw_text, json.loads(raw_text)

def daily_rows(payload):
    if isinstance(payload, list):
        return payload
    for key in LIST_KEYS:
        if isinstance(payload.get(key), list):
            return payload[key]
    if isinstance(payload.get("latest"), dict):
        return [payload["latest"]]
    raise ValueError(f"Tidak menemukan list data harian pada response keys: {list(payload.keys())}")


def load_staging(rows_list, http_status, raw_text):
    records = [
        {"payload": json.dumps(item), "http_status": http_status, "batch_id": batch_id, "source_system": "straits_live_api"}
        for item in rows_list
    ]
    # Satu transaksi: bila gagal, isi staging sebelumnya tetap utuh.
    with engine.begin() as conn:
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS stg.raw_api_archive (
                archive_id    BIGSERIAL PRIMARY KEY,
                batch_id      TEXT NOT NULL,
                extracted_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
                http_status   INT NOT NULL,
                source_url    TEXT NOT NULL,
                raw_payload   JSONB NOT NULL
            );
        """))
        conn.execute(
            text("""
                INSERT INTO stg.raw_api_archive (batch_id, http_status, source_url, raw_payload)
                VALUES (:b, :st, :url, CAST(:raw AS jsonb))
            """),
            {"b": batch_id, "st": http_status, "url": URL, "raw": raw_text},
        )
        conn.execute(text("TRUNCATE TABLE stg.stg_hormuz_transits_raw"))
        conn.execute(
            text("""
                INSERT INTO stg.stg_hormuz_transits_raw (payload, http_status, batch_id, source_system)
                VALUES (CAST(:payload AS jsonb), :http_status, :batch_id, :source_system)
            """),
            records,
        )
    return len(records)


def main():
    try:
        http_status, raw_text, payload = fetch()
        rows_list = daily_rows(payload)
        if not rows_list:
            raise ValueError("Response API tidak berisi baris data")
        n = load_staging(rows_list, http_status, raw_text)
        write_log("OK", n)
        print(f"batch: {batch_id} | http_status: {http_status} | baris API dimuat ke stg: {n}")
        return 0
    except Exception as e:
        if isinstance(e, urllib.error.HTTPError):
            pesan = f"HTTP {e.code} dari API: {e.reason}"
        elif isinstance(e, urllib.error.URLError):
            pesan = f"API tidak dapat dijangkau: {e.reason}"
        else:
            pesan = f"{type(e).__name__}: {e}"
        print("GAGAL:", pesan, file=sys.stderr)
        try:
            write_log("FAILED", message=pesan[:500])
        except Exception:
            print("Catatan kegagalan juga tidak dapat ditulis ke stg.etl_log.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())