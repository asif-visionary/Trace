<#
.SYNOPSIS
    Backup Trace PostgreSQL database (or fallback SQLite DB), permanent evidence storage, and generated reports.
.EXAMPLE
    powershell -ExecutionPolicy Bypass -File scripts/backup_trace.ps1 -BackupRoot C:\TraceBackups
#>
param(
    [string]$BackupRoot = ".\backups",
    [string]$PgDumpExe = "C:\Program Files\PostgreSQL\18\bin\pg_dump.exe"
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
$Timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
$TargetDir = Join-Path $BackupRoot "trace_backup_$Timestamp"
New-Item -ItemType Directory -Force -Path $TargetDir | Out-Null

Write-Host "[1/3] Backing up Trace database..." -ForegroundColor Cyan
$DbUrl = $env:DATABASE_URL
if (-not $DbUrl -and (Test-Path (Join-Path $RepoRoot ".env"))) {
    Get-Content (Join-Path $RepoRoot ".env") | ForEach-Object {
        if ($_ -match "^DATABASE_URL=(.+)$") {
            $DbUrl = $Matches[1].Trim()
        }
    }
}

if ($DbUrl -and $DbUrl -match "^postgresql") {
    if (-not (Test-Path $PgDumpExe)) {
        throw "pg_dump.exe not found at $PgDumpExe"
    }
    # Normalize SQLAlchemy driver prefix postgresql+psycopg:// -> postgresql:// for libpq tools
    $PgUri = $DbUrl -replace "^postgresql\+psycopg://", "postgresql://"
    $DumpFile = Join-Path $TargetDir "trace_db.dump"
    & $PgDumpExe "--format=custom" "--no-owner" "--no-privileges" "--file=$DumpFile" "$PgUri"
    if ($LASTEXITCODE -ne 0) {
        throw "pg_dump failed with exit code $LASTEXITCODE"
    }
    Write-Host "PostgreSQL custom dump written to $DumpFile"
}
elseif (Test-Path (Join-Path $RepoRoot "backend\storage\trace_local.db")) {
    Copy-Item (Join-Path $RepoRoot "backend\storage\trace_local.db") (Join-Path $TargetDir "trace_local.db")
    Write-Host "Copied local SQLite fallback DB to $TargetDir\trace_local.db"
}
else {
    Write-Warning "No PostgreSQL DATABASE_URL or trace_local.db found; skipping database dump."
}

Write-Host "[2/3] Archiving permanent evidence storage (backend/storage/evidence & derived)..." -ForegroundColor Cyan
$EvidenceZip = Join-Path $TargetDir "evidence_storage.zip"
$StorageEvidence = Join-Path $RepoRoot "backend\storage\evidence"
$StorageDerived = Join-Path $RepoRoot "backend\storage\derived"
$PathsToZip = @($StorageEvidence, $StorageDerived) | Where-Object { Test-Path $_ }
if ($PathsToZip.Count -gt 0) {
    Compress-Archive -Path $PathsToZip -DestinationPath $EvidenceZip -Force
    Write-Host "Evidence storage archive created: $EvidenceZip"
}

Write-Host "[3/3] Archiving generated PDF reports..." -ForegroundColor Cyan
$ReportsZip = Join-Path $TargetDir "generated_reports.zip"
$StorageReports = Join-Path $RepoRoot "backend\storage\reports"
if (Test-Path $StorageReports) {
    Compress-Archive -Path $StorageReports -DestinationPath $ReportsZip -Force
    Write-Host "Reports archive created: $ReportsZip"
}

# Write SHA-256 verification manifest for backup files
Get-ChildItem -Path $TargetDir -File | ForEach-Object {
    $hash = (Get-FileHash -Path $_.FullName -Algorithm SHA256).Hash.ToLower()
    "$hash  $($_.Name)"
} | Set-Content -Path (Join-Path $TargetDir "SHA256SUMS.txt") -Encoding UTF8

Write-Host "Backup complete: $TargetDir" -ForegroundColor Green
