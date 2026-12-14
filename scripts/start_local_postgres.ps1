$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $repoRoot

$python = Join-Path $repoRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) {
    throw "Python environment not found. Follow LOCAL_POSTGRES.md to create .venv and install requirements."
}

$dbPasswordSecure = Read-Host "Password for PostgreSQL user vellora_local" -AsSecureString
$dbPasswordPtr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($dbPasswordSecure)
try {
    $dbPassword = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($dbPasswordPtr)
    $encodedPassword = [uri]::EscapeDataString($dbPassword)
    $env:DATABASE_URL = "postgresql+psycopg2://vellora_local:$encodedPassword@127.0.0.1:5432/vellora_local"
}
finally {
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($dbPasswordPtr)
    $dbPassword = $null
    $encodedPassword = $null
}

$env:VELLORA_ENV = "development"
$secretDirectory = Join-Path $env:LOCALAPPDATA "Vellora"
$secretPath = Join-Path $secretDirectory "development-secret-key.txt"
if (-not (Test-Path $secretPath)) {
    New-Item -ItemType Directory -Force -Path $secretDirectory | Out-Null
    $secret = (& $python -c "import secrets; print(secrets.token_hex(32))").Trim()
    if ($LASTEXITCODE -ne 0 -or -not $secret) {
        throw "Could not generate the local Flask secret key."
    }
    Set-Content -Path $secretPath -Value $secret -NoNewline
}
$env:SECRET_KEY = (Get-Content -Raw $secretPath).Trim()

Write-Host "Applying database migrations..."
& $python -m flask --app app db upgrade
if ($LASTEXITCODE -ne 0) { throw "Database migration failed. Vellora was not started." }

Write-Host "Starting Vellora at http://127.0.0.1:5000"
& $python -m flask --app app run --debug --host 127.0.0.1 --port 5000
