# Menyalin data yang dibaca dashboard dari database lokal ke database hosting (Neon, Supabase, dll.).
# Dijalankan dari folder proyek (sql\export_pub.sql harus ada):
#   .\deploy_db.ps1
# Skrip meminta connection string, atau berikan langsung:  .\deploy_db.ps1 -ConnString 'postgresql://...'
# PERINGATAN: skema mart, stg, dan cln di database hosting dihapus lalu dibuat ulang.
param([string]$ConnString)

$ErrorActionPreference = "Stop"
$Container = "postgres_dwh"
$Db        = "hormuz_dwh"
$User      = "postgres"
$ExportSql = "export_pub.sql"

if (-not (Test-Path $ExportSql)) { throw "Berkas tidak ditemukan: $ExportSql" }
if (-not $ConnString) { $ConnString = Read-Host "Connection string database hosting (postgresql://...)" }
if ($ConnString -notmatch "^postgres(ql)?://") { throw "Connection string harus diawali postgresql://" }

function Step($text) { Write-Host ""; Write-Host "== $text" -ForegroundColor Cyan }

function Remote-Sql($sql) {
    docker exec $Container psql $ConnString -v ON_ERROR_STOP=1 -c $sql
    if ($LASTEXITCODE -ne 0) { throw "Gagal menjalankan SQL di database hosting" }
}

Step "1/5 Salin objek dashboard menjadi tabel biasa (database lokal)"
Get-Content $ExportSql -Raw -Encoding UTF8 | docker exec -i $Container psql -U $User -d $Db -v ON_ERROR_STOP=1
if ($LASTEXITCODE -ne 0) { throw "Gagal menjalankan $ExportSql" }

Step "2/5 Ekspor ke berkas di dalam container"
docker exec $Container pg_dump -U $User -d $Db -n pub_mart -n pub_stg -n pub_cln --no-owner --no-privileges -f /tmp/pub.sql
if ($LASTEXITCODE -ne 0) { throw "pg_dump gagal" }

Step "3/5 Kosongkan skema lama di database hosting"
Remote-Sql "DROP SCHEMA IF EXISTS mart, stg, cln, pub_mart, pub_stg, pub_cln CASCADE;"

Step "4/5 Impor ke database hosting"
docker exec $Container psql $ConnString -v ON_ERROR_STOP=1 -q -f /tmp/pub.sql
if ($LASTEXITCODE -ne 0) { throw "Impor gagal" }

Step "5/5 Ganti nama skema dan verifikasi"
Remote-Sql "ALTER SCHEMA pub_mart RENAME TO mart; ALTER SCHEMA pub_stg RENAME TO stg; ALTER SCHEMA pub_cln RENAME TO cln;"
Remote-Sql "SELECT table_schema AS skema, count(*) AS tabel FROM information_schema.tables WHERE table_schema IN ('mart','stg','cln') GROUP BY 1 ORDER BY 1;"
Remote-Sql "SELECT (SELECT count(*) FROM mart.mv_hormuz_risk_detail) AS risk_detail, (SELECT count(*) FROM mart.mv_hormuz_daily_transit_trend) AS tren, (SELECT count(*) FROM mart.mv_port_activity_monthly) AS pelabuhan_bulanan;"

# Hapus salinan sementara di database lokal
docker exec $Container psql -U $User -d $Db -c "DROP SCHEMA IF EXISTS pub_mart, pub_stg, pub_cln CASCADE;" | Out-Null

Write-Host ""
Write-Host "Selesai. Data hosting sama dengan database lokal saat ini." -ForegroundColor Green