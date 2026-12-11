# 🚢 Maritime Chokepoint & Port Activity BI Dashboard — PT Bahari Nusantara

Sistem **Data Warehouse (DWH)** dan **Business Intelligence (BI) Dashboard** interaktif untuk memantau risiko transit maritim di Selat Hormuz serta dinamika aktivitas pelabuhan global (2019–2024). Proyek ini mengintegrasikan data historis pelabuhan dan catatan risiko transit ke dalam arsitektur empat lapis (*multi-layer DWH*) yang dioptimalkan dengan *materialized view* untuk analitik cepat.

---

## 🏗️ Arsitektur Data Warehouse

Basis data dibangun di atas **PostgreSQL (Neon Serverless)** dengan pemisahan empat skema utama guna menjamin kualitas data, kemudahan audit, dan kecepatan kueri antarmuka:

| Lapisan Skema | Peran Utama | Contoh Objek |
| :--- | :--- | :--- |
| **`stg`** *(Staging)* | Menyimpan data mentah hasil ekstraksi CSV & API serta catatan audit proses ETL. | `stg_transit_risk_raw`, `etl_log` |
| **`cln`** *(Cleansed)* | Data hasil standardisasi format tanggal, pembersihan nilai kosong, dan pemetaan entitas. | `cln_transit_risk`, `cln_port_activity` |
| **`dw`** *(Data Warehouse)* | Model dimensional (*Star Schema*) berisi tabel dimensi (*surrogate key*) dan tabel fakta. | `dim_date`, `dim_port`, `dim_destination`, `fact_transit_risk`, `fact_port_activity` |
| **`mart`** *(Data Mart)* | *Materialized View* teragregasi yang dibaca langsung oleh aplikasi *dashboard*. | `mv_hormuz_daily_risk_summary`, `mv_hormuz_risk_detail`, `mv_port_activity_monthly` |

---

## 📁 Struktur Direktori Repositori

```text
BI-dwh/
├── app.py                  # Aplikasi utama dashboard interaktif (Streamlit)
├── etl/                    # Skrip pipeline Extract, Transform, Load (Python)
│   ├── db.py               # Manajemen koneksi SQLAlchemy & connection pooling
│   ├── extract_hormuz_api.py
│   └── load_hormuz_csv.py
├── sql/                    # Skrip DDL & DML (skema stg, cln, dw, mart, indeks)
├── data/                   # Dataset sumber terkompresi (.csv.gz) untuk reproduksi ETL
├── .env.example            # Template konfigurasi koneksi database (mode Read-Only)
├── .gitignore              # Pengecualian file kredensial (.env) dan cache lokal
└── requirements.txt        # Daftar pustaka Python yang dibutuhkan
