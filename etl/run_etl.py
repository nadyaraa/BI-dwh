import os
import subprocess
import sys
import time
from pathlib import Path
import psycopg2

API_SCRIPT = Path("etl/extract_hormuz_api.py")
SQL_API_LOAD = Path("sql/07_load_dw_hormuz_api.sql")
CSV_LOADER = Path("etl/load_hormuz_csv.py")
SQL_CLEAN = Path("sql/04_clean_hormuz.sql")
SQL_LOAD_DW = Path("sql/05_load_dw_hormuz.sql")
SQL_MART_RD = Path("sql/13_mart_risk_detail.sql")
SQL_MART_TR = Path("sql/08_mart_hormuz_daily.sql")

REFRESH_SQL = """
REFRESH MATERIALIZED VIEW mart.mv_hormuz_daily_risk_summary;
REFRESH MATERIALIZED VIEW mart.mv_hormuz_destination_commodity_risk;
REFRESH MATERIALIZED VIEW mart.mv_hormuz_mapped_ports_summary;
"""

current_step = ""

def step(label: str):
    global current_step
    current_step = label
    print(f"\n== {label}", flush=True)

def run_py(script_path: Path, retries: int = 1):
    for attempt in range(1, retries + 1):
        step(f"Python: {script_path} (percobaan {attempt} dari {retries})")
        result = subprocess.run([sys.executable, str(script_path)])
        if result.returncode == 0:
            return
        if attempt < retries:
            time.sleep(10)
    raise RuntimeError(f"Gagal: {script_path}")

def run_sql_text(conn, label: str, sql_text: str):
    step(label)
    with conn.cursor() as cur:
        cur.execute(sql_text)
    conn.commit()

def run_sql_file(conn, file_path: Path):
    run_sql_text(conn, f"SQL: {file_path}", file_path.read_text(encoding="utf-8"))

def main():
    db_url = os.getenv("DB_URL")
    if not db_url:
        print("ERROR: DB_URL belum diatur.", file=sys.stderr)
        sys.exit(1)

    skip_api = os.getenv("SKIP_API", "false").lower() == "true"
    trigger = os.getenv("GITHUB_EVENT_NAME", "manual_local")
    started = time.time()
    conn = psycopg2.connect(db_url)

    try:
        run_py(CSV_LOADER)
        api_loaded = False
        if not skip_api and API_SCRIPT.exists():
            run_py(API_SCRIPT, retries=3)
            api_loaded = True

        run_sql_file(conn, SQL_CLEAN)
        run_sql_file(conn, SQL_LOAD_DW)
        if api_loaded:
            run_sql_file(conn, SQL_API_LOAD)

        run_sql_text(conn, "Refresh mart ringkasan", REFRESH_SQL)
        run_sql_file(conn, SQL_MART_RD)
        run_sql_file(conn, SQL_MART_TR)

        step("Catat log")
        with conn.cursor() as cur:
            cur.execute("""
                ALTER TABLE stg.etl_log ADD COLUMN IF NOT EXISTS message TEXT;
                INSERT INTO stg.etl_log (batch_id, stage, status, message)
                VALUES ('pipeline', 'full_pipeline', 'OK', %s);
            """, (f"trigger={trigger}",))
        conn.commit()

        minutes = round((time.time() - started) / 60, 1)
        print(f"\nETL selesai dalam {minutes} menit.", flush=True)
    except Exception as exc:
        conn.rollback()
        pesan = f"{current_step} - {exc}"[:400]
        print(f"\nETL GAGAL: {pesan}", file=sys.stderr)
        try:
            with conn.cursor() as cur:
                cur.execute("""
                    ALTER TABLE stg.etl_log ADD COLUMN IF NOT EXISTS message TEXT;
                    INSERT INTO stg.etl_log (batch_id, stage, status, message)
                    VALUES ('pipeline', 'full_pipeline', 'FAILED', %s);
                """, (f"[{trigger}] {pesan}",))
            conn.commit()
        except Exception:
            pass
        sys.exit(1)
    finally:
        conn.close()

if __name__ == "__main__":
    main()