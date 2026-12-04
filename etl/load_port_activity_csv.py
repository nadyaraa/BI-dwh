import os
import uuid
import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import create_engine, text

load_dotenv()

user = os.getenv("DB_USER", "postgres")
password = os.getenv("DB_PASSWORD", "")
dbname = os.getenv("DB_NAME", "hormuz_dwh")
host = os.getenv("DB_HOST", "localhost")
port = os.getenv("DB_PORT", "5433")

engine = create_engine(f"postgresql+psycopg2://{user}:{password}@{host}:{port}/{dbname}")

batch_id = uuid.uuid4().hex[:12]

# 1. Load map_destination_port.csv
map_path = "data/map_destination_port.csv"
df_map = pd.read_csv(map_path, dtype=str).fillna("")
df_map["batch_id"] = batch_id
df_map["source_system"] = "csv_map_destination_port"

with engine.begin() as conn:
    conn.execute(text("TRUNCATE TABLE stg.stg_map_destination_port"))

df_map.to_sql(
    "stg_map_destination_port",
    engine,
    schema="stg",
    if_exists="append",
    index=False,
    chunksize=1000,
)
print(f"map_destination_port dimuat: {len(df_map)} baris")

# 2. Load Daily_Port_Activity_Data_and_Trade_Estimates.csv per chunk
port_path = "data/Daily_Port_Activity_Data_and_Trade_Estimates.csv"
with engine.begin() as conn:
    conn.execute(text("TRUNCATE TABLE stg.stg_port_activity_raw"))

total_rows = 0
for chunk in pd.read_csv(port_path, dtype=str, chunksize=50000):
    chunk = chunk.fillna("")
    chunk["batch_id"] = batch_id
    chunk["source_system"] = "csv_daily_port_activity"
    chunk.to_sql(
        "stg_port_activity_raw",
        engine,
        schema="stg",
        if_exists="append",
        index=False,
        chunksize=2000,
    )
    total_rows += len(chunk)
    print(f"Progress port activity: {total_rows:,} baris...")

with engine.begin() as conn:
    conn.execute(
        text("""
            INSERT INTO stg.etl_log (batch_id, stage, status, rows_in, rows_out)
            VALUES (:b, 'extract_port_activity_csv', 'OK', :n, :n)
        """),
        {"b": batch_id, "n": total_rows},
    )

print(f"Selesai! batch: {batch_id} | total baris port activity di stg: {total_rows:,}")