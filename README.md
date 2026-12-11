# Maritime Chokepoint & Port Activity BI Dashboard - PT Bahari Nusantara

Sistem **Data Warehouse (DWH)** dan **Business Intelligence (BI) Dashboard** interaktif untuk memantau risiko transit maritim di Selat Hormuz serta dinamika aktivitas pelabuhan global (2019-2024). Proyek ini mengintegrasikan data historis pelabuhan dan catatan risiko transit ke dalam arsitektur empat lapis (*multi-layer DWH*) yang dioptimalkan dengan *materialized view* untuk analitik cepat.

---

## Arsitektur Data Warehouse

Basis data dibangun di atas **PostgreSQL (Neon Serverless)** dengan pemisahan empat skema utama guna menjamin kualitas data, kemudahan audit, dan kecepatan kueri antarmuka:

| Lapisan Skema | Peran Utama | Contoh Objek |
| :--- | :--- | :--- |
| `stg` *(Staging)* | Menyimpan data mentah hasil ekstraksi CSV & API serta catatan audit proses ETL. | `stg_transit_risk_raw`, `etl_log` |
| `cln` *(Cleansed)* | Data hasil standardisasi format tanggal, pembersihan nilai kosong, dan pemetaan entitas. | `cln_transit_risk`, `cln_port_activity` |
| `dw` *(Data Warehouse)* | Model dimensional (*Star Schema*) berisi tabel dimensi (*surrogate key*) dan tabel fakta. | `dim_date`, `dim_port`, `dim_destination`, `fact_transit_risk`, `fact_port_activity` |
| `mart` *(Data Mart)* | *Materialized View* teragregasi yang dibaca langsung oleh aplikasi *dashboard*. | `mv_hormuz_daily_risk_summary`, `mv_hormuz_risk_detail`, `mv_port_activity_monthly` |

---

## Struktur Direktori Repositori

```text
BI-dwh/
|-- app.py                  # Aplikasi utama dashboard interaktif (Streamlit)
|-- etl/                    # Skrip pipeline Extract, Transform, Load (Python)
|   |-- db.py               # Manajemen koneksi SQLAlchemy & connection pooling
|   |-- extract_hormuz_api.py
|   `-- load_hormuz_csv.py
|-- sql/                    # Skrip DDL & DML (skema stg, cln, dw, mart, indeks)
|-- data/                   # Dataset sumber terkompresi (.csv.gz) untuk reproduksi ETL
|-- .env.example            # Template konfigurasi koneksi database (mode Read-Only)
|-- .gitignore              # Pengecualian file kredensial (.env) dan cache lokal
`-- requirements.txt        # Daftar pustaka Python yang dibutuhkan
```

---

## Cara Menjalankan Dashboard Secara Lokal

Terdapat dua opsi untuk menjalankan proyek ini setelah melakukan *clone* repositori.

### Opsi A: Jalankan Langsung dengan Database Cloud (Direkomendasikan)

Gunakan opsi ini untuk langsung membuka *dashboard* tanpa perlu mengulang proses pemuatan >1 juta baris data. Kredensial pada `.env.example` telah dikonfigurasi dengan hak akses **Baca-Saja (*Read-Only*)** ke database Neon.

1. **Clone repositori dan masuk ke direktori proyek:**

   ```bash
   git clone [https://github.com/nadyaraa/BI-dwh.git](https://github.com/nadyaraa/BI-dwh.git)
   cd BI-dwh
   ```

2. **Buat dan aktifkan *virtual environment* (opsional namun disarankan):**

   ```bash
   # Windows (PowerShell)
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1

   # macOS / Linux
   python3 -m venv .venv
   source .venv/bin/activate
   ```

3. **Instal seluruh pustaka yang diperlukan:**

   ```bash
   pip install -r requirements.txt
   ```

4. **Siapkan konfigurasi lingkungan (`.env`):**

   ```bash
   # Windows (PowerShell)
   Copy-Item .env.example .env

   # macOS / Linux
   cp .env.example .env
   ```

5. **Jalankan aplikasi *dashboard*:**

   ```bash
   streamlit run app.py
   ```

   *Dashboard* akan otomatis terbuka di peramban pada alamat `http://localhost:8501`.

---

### Opsi B: Reproduksi Pipeline ETL Penuh pada Database PostgreSQL Mandiri

Gunakan opsi ini jika Anda ingin membangun ulang skema basis data dan memuat dataset dari awal menggunakan database PostgreSQL/Neon milik Anda sendiri:

1. Siapkan database PostgreSQL kosong (versi 15 atau lebih baru).
2. Salin `.env.example` menjadi `.env`, lalu ubah isinya menggunakan kredensial pemilik (*owner*) database Anda sendiri (`DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`, `DB_NAME`).
3. Eksekusi skrip DDL pada folder `sql/` secara berurutan untuk membentuk skema `stg`, `cln`, `dw`, dan `mart`.
4. Jalankan skrip pemuatan ETL pada folder `etl/` untuk memproses berkas sumber di dalam direktori `data/`.
5. Jalankan `streamlit run app.py` untuk menampilkan hasil pada *dashboard*.

> *Catatan: Pemuatan ulang menggunakan Opsi B akan menghasilkan metrik historis pelabuhan yang identik dengan dokumen laporan (periode 2023-2024), sedangkan metrik pemantauan Selat Hormuz dari endpoint API eksternal bersifat dinamis mengikuti waktu eksekusi pipeline ETL.*

---

## Fitur Utama Dashboard

* **Ringkasan Eksekutif & KPI Risiko:** Memantau total transit, total biaya transit (USD), penalti pengalihan rute (*reroute penalty*), rata-rata keterlambatan (*days delayed*), serta nilai aset berisiko (*asset value at risk*).
* **Analisis Rute, Komoditas & Pengawalan:** Komparasi tingkat pengalihan rute berdasarkan pelabuhan tujuan, kelompok komoditas, status pengawalan angkatan laut, dan bendera kapal.
* **Tren Aktivitas Pelabuhan Global:** Visualisasi volume panggilan kapal (*port calls*) dan kapasitas impor/ekspor bulanan lintas pelabuhan dunia.
* **Indikator Kesegaran Data & Bantuan:** Dilengkapi penanda waktu pembaruan terakhir dari `stg.etl_log` serta glosarium definisi metrik untuk memudahkan pengguna operasional.

---

## Teknologi yang Digunakan

* **Bahasa & Pemrosesan Data:** Python 3.11+, Pandas, SQLAlchemy, Psycopg2
* **Basis Data:** PostgreSQL (Neon Cloud Serverless)
* **Visualisasi & Antarmuka:** Streamlit, Plotly
