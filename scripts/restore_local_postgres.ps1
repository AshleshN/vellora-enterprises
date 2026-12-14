param(
    [Parameter(Mandatory = $true)]
    [string]$BackupFile
)

$ErrorActionPreference = "Stop"
if (-not (Test-Path -LiteralPath $BackupFile -PathType Leaf)) {
    throw "Backup file not found: $BackupFile"
}

Write-Host "WARNING: This replaces objects in the local vellora_local database."
Write-Host "Make a fresh backup first if the current database contains anything important."
$confirmation = Read-Host "Type RESTORE to continue"
if ($confirmation -cne "RESTORE") {
    Write-Host "Restore cancelled."
    exit 0
}

$dbPasswordSecure = Read-Host "Password for PostgreSQL user vellora_local" -AsSecureString
$dbPasswordPtr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($dbPasswordSecure)
try {
    $env:PGPASSWORD = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($dbPasswordPtr)
    & pg_restore --host 127.0.0.1 --port 5432 --username vellora_local --dbname vellora_local --clean --if-exists --no-owner $BackupFile
    if ($LASTEXITCODE -ne 0) {
        throw "pg_restore reported an error. Review the output before using the database."
    }
    Write-Host "Restore completed."
}
finally {
    $env:PGPASSWORD = $null
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($dbPasswordPtr)
}
