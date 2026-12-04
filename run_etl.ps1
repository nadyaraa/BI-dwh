# Menjalankan ETL penuh: sumber -> stg -> cln -> dw -> mart.
# Jalankan dari folder proyek (yang berisi etl\ dan sql\):   .\run_etl.ps1
# Container PostgreSQL harus aktif (docker start postgres_dwh).
param([switch]$SkipApi)

$ErrorActionPreference = "Stop"
$Container = "postgres_dwh"
$Db        = "hormuz_dwh"
$User      = "postgres"

# Skrip ekstraksi data API Selat Hormuz. Ganti dengan nama berkas milikmu; dilewati bila tidak ada.
$ApiScript  = "etl\extract_hormuz_api.py"
$SqlApiLoad = "sql\07_load_dw_hormuz_api.sql"

$CsvLoader = "etl\load_hormuz_csv.py"
$SqlClean  = "sql\04_clean_hormuz.sql"
$SqlLoadDw = "sql\05_load_dw_hormuz.sql"
$SqlMartRd = "sql\13_mart_risk_detail.sql"
$SqlMartTr = "sql\08_mart_hormuz_daily.sql"

foreach ($f in @($CsvLoader, $SqlApiLoad, $SqlClean, $SqlLoadDw, $SqlMartRd, $SqlMartTr)) {
    if (-not (Test-Path $f)) { throw "Berkas tidak ditemukan: $f (sesuaikan nama di bagian atas skrip)" }
}

$script:current = ""
function Step($text) { $script:current = $text; Write-Host ""; Write-Host "== $text" -ForegroundColor Cyan }

function Run-Py($file, $retries = 1) {
    for ($i = 1; $i -le $retries; $i++) {
        Step "Python: $file (percobaan $i dari $retries)"
        python $file
        if ($LASTEXITCODE -eq 0) { return }
        if ($i -lt $retries) { Write-Host "Gagal, mencoba lagi dalam 10 detik..." -ForegroundColor Yellow; Start-Sleep -Seconds 10 }
    }
    throw "Gagal: $file"
}

function Run-Sql($file) {
    Step "SQL: $file"
    Get-Content $file -Raw -Encoding UTF8 | docker exec -i $Container psql -U $User -d $Db -v ON_ERROR_STOP=1
    if ($LASTEXITCODE -ne 0) { throw "Gagal: $file" }
}

function Run-SqlText($label, $sql) {
    Step $label
    $sql | docker exec -i $Container psql -U $User -d $Db -v ON_ERROR_STOP=1
    if ($LASTEXITCODE -ne 0) { throw "Gagal: $label" }
}

$RefreshSql = @'
REFRESH MATERIALIZED VIEW mart.mv_hormuz_daily_risk_summary;
REFRESH MATERIALIZED VIEW mart.mv_hormuz_destination_commodity_risk;
REFRESH MATERIALIZED VIEW mart.mv_hormuz_mapped_ports_summary;
'@

$started = Get-Date

try {

    # 1. Extract + load ke staging
    Run-Py $CsvLoader
    $apiLoaded = $false
    if (-not $SkipApi) {
        if (Test-Path $ApiScript) {
            Run-Py $ApiScript 3
            $apiLoaded = $true
        } else {
            Write-Host "Lewati ekstraksi API: $ApiScript tidak ditemukan." -ForegroundColor Yellow
        }
    }

    # 2. Transform dan load ke dw
    Run-Sql $SqlClean
    Run-Sql $SqlLoadDw
    if ($apiLoaded) {
        Run-Sql $SqlApiLoad
    } else {
        Write-Host "Peringatan: tren API Hormuz dilewati (07_load_dw_hormuz_api.sql tidak dijalankan)." -ForegroundColor Yellow
    }

    # 3. Mart
    Run-SqlText "Refresh mart ringkasan" $RefreshSql
    Run-Sql $SqlMartRd
    Run-Sql $SqlMartTr

    # 4. Catat selesai (dipakai sidebar dashboard untuk waktu ETL terakhir)
    Run-SqlText "Catat log" "INSERT INTO stg.etl_log (batch_id, stage, status) VALUES ('pipeline', 'full_pipeline', 'OK');"

}
catch {
    $pesan = ("$script:current - " + $_.Exception.Message) -replace "'", "''"
    if ($pesan.Length -gt 400) { $pesan = $pesan.Substring(0, 400) }
    Write-Host ""
    Write-Host "ETL GAGAL: $pesan" -ForegroundColor Red
    try {
        "ALTER TABLE stg.etl_log ADD COLUMN IF NOT EXISTS message TEXT; INSERT INTO stg.etl_log (batch_id, stage, status, message) VALUES ('pipeline', 'full_pipeline', 'FAILED', '$pesan');" |
            docker exec -i $Container psql -U $User -d $Db -v ON_ERROR_STOP=1 | Out-Null
    } catch { Write-Host "Kegagalan tidak dapat dicatat ke stg.etl_log." -ForegroundColor Yellow }
    exit 1
}

$menit = [math]::Round(((Get-Date) - $started).TotalMinutes, 1)
Write-Host ""
Write-Host "ETL selesai dalam $menit menit. Tekan 'Muat ulang data' di dashboard." -ForegroundColor Green