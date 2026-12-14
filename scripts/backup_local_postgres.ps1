$ErrorActionPreference = "Stop"

$dbPasswordSecure = Read-Host "Password for PostgreSQL user vellora_local" -AsSecureString
$dbPasswordPtr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($dbPasswordSecure)
try {
    $env:PGPASSWORD = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($dbPasswordPtr)
    $backupDirectory = Join-Path $env:USERPROFILE "VelloraBackups"
    New-Item -ItemType Directory -Force -Path $backupDirectory | Out-Null
    $stamp = Get-Date -Format "yyyyMMdd_HHmmss"
    $backupFile = Join-Path $backupDirectory "vellora_$stamp.dump"

    & pg_dump --host 127.0.0.1 --port 5432 --username vellora_local --dbname vellora_local --format custom --file $backupFile
    if ($LASTEXITCODE -ne 0) {
        Remove-Item -LiteralPath $backupFile -ErrorAction SilentlyContinue
        throw "pg_dump failed. Check PostgreSQL is running and the password is correct."
    }
    Write-Host "Backup created: $backupFile"
    Write-Host "Copy this file to a separate drive or secure cloud location as well."
}
finally {
    $env:PGPASSWORD = $null
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($dbPasswordPtr)
}
