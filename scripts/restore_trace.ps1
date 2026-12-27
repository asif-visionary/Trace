<#
.SYNOPSIS
    Restore Trace PostgreSQL database (or fallback SQLite DB), evidence storage, and generated reports from a backup folder.
.EXAMPLE
    powershell -ExecutionPolicy Bypass -File scripts/restore_trace.ps1 -BackupDir .\backups\trace_backup_20261210_120000
#>
param(
    [Parameter(Mandatory = $true)]
    [string]$BackupDir,
    [string]$PgRestoreExe = "C:\Program Files\PostgreSQL\18\bin\pg_restore.exe"
)

$ErrorActionPreference = "Stop"
if (-not (Test-Path $BackupDir)) {
    throw "Backup directory not found: $BackupDir"
}

$RepoRoot = Split-Path -Parent $PSScriptRoot
$SumsFile = Join-Path $BackupDir "SHA256SUMS.txt"
if (Test-Path $SumsFile) {
    Write-Host "[0/3] Verifying backup SHA-256 manifest..." -ForegroundColor Cyan
    Get-Content $SumsFile | ForEach-Object {
        if ($_ -match "^([0-9a-f]{64})\s+(.+)$") {
            $expected = $Matches[1]
            $fname = $Matches[2].Trim()
            $fpath = Join-Path $BackupDir $fname
            if (Test-Path $fpath) {
                $actual = (Get-FileHash -Path $fpath -Algorithm SHA256).Hash.ToLower()
                if ($actual -ne $expected) {
                    throw "Checksum mismatch for ${fname}: expected $expected, got $actual"
                }
            }
        }
    }
}

Write-Host "[1/3] Restoring Trace database..." -ForegroundColor Cyan
$DumpFile = Join-Path $BackupDir "trace_db.dump"
$SqliteBackup = Join-Path $BackupDir "trace_local.db"

if (Test-Path $DumpFile) {
    $DbUrl = $env:DATABASE_URL
    if (-not $DbUrl -and (Test-Path (Join-Path $RepoRoot ".env"))) {
        Get-Content (Join-Path $RepoRoot ".env") | ForEach-Object {
            if ($_ -match "^DATABASE_URL=(.+)$") {
                $DbUrl = $Matches[1].Trim()
            }
        }
    }
    if (-not $DbUrl -or -not ($DbUrl -match "^postgresql")) {
        throw "PostgreSQL dump found, but DATABASE_URL is missing or not postgresql."
    }
    $PgUri = $DbUrl -replace "^postgresql\+psycopg://", "postgresql://"
    & $PgRestoreExe "--clean" "--if-exists" "--no-owner" "--no-privileges" "--dbname=$PgUri" "$DumpFile"
    if ($LASTEXITCODE -ne 0) {
        throw "pg_restore failed with exit code $LASTEXITCODE"
    }
    Write-Host "PostgreSQL database restored cleanly."
}
elseif (Test-Path $SqliteBackup) {
    New-Item -ItemType Directory -Force -Path (Join-Path $RepoRoot "backend\storage") | Out-Null
    Copy-Item $SqliteBackup (Join-Path $RepoRoot "backend\storage\trace_local.db") -Force
    Write-Host "Restored local SQLite fallback DB."
}

Write-Host "[2/3] Restoring preserved evidence storage..." -ForegroundColor Cyan
$EvidenceZip = Join-Path $BackupDir "evidence_storage.zip"
if (Test-Path $EvidenceZip) {
    Expand-Archive -Path $EvidenceZip -DestinationPath (Join-Path $RepoRoot "backend\storage") -Force
    Write-Host "Evidence storage restored."
}

Write-Host "[3/3] Restoring generated reports..." -ForegroundColor Cyan
$ReportsZip = Join-Path $BackupDir "generated_reports.zip"
if (Test-Path $ReportsZip) {
    Expand-Archive -Path $ReportsZip -DestinationPath (Join-Path $RepoRoot "backend\storage") -Force
    Write-Host "Reports restored."
}

Write-Host "Restore complete from $BackupDir" -ForegroundColor Green
