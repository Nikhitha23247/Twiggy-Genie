param(
    [switch]$RunEvals
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot
$Port = 8001
$BaseUrl = "http://127.0.0.1:$Port"
$McpUrl = "$BaseUrl/mcp"
$ServerProcess = $null

Write-Host "=== Twiggy Genie full local verification ===" -ForegroundColor Cyan

if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "Created .env from .env.example. Add GEMINI_API_KEY before running Genie/evals." -ForegroundColor Yellow
}

Write-Host "[1/6] Installing Python requirements..."
python -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw "Python dependency installation failed." }

Write-Host "[2/6] Running Python unit/contract tests..."
python -m pytest -q
if ($LASTEXITCODE -ne 0) { throw "Python tests failed." }

Write-Host "[3/6] Building React frontend..."
Push-Location "genie_frontend"
try {
    npm ci
    if ($LASTEXITCODE -ne 0) { throw "npm ci failed." }
    npm run build
    if ($LASTEXITCODE -ne 0) { throw "Frontend build failed." }
}
finally { Pop-Location }

Write-Host "[4/6] Starting isolated local API/MCP server on port $Port..."
$env:MCP_URL = $McpUrl
$env:TWIGGY_API_BASE_URL = $BaseUrl
$OutLog = Join-Path $ProjectRoot "verification-server.out.log"
$ErrLog = Join-Path $ProjectRoot "verification-server.err.log"
$ServerProcess = Start-Process -FilePath "python" `
    -ArgumentList @("-m", "uvicorn", "Backend.main:app", "--host", "127.0.0.1", "--port", "$Port") `
    -WorkingDirectory $ProjectRoot -PassThru -WindowStyle Hidden `
    -RedirectStandardOutput $OutLog -RedirectStandardError $ErrLog

try {
    $Ready = $false
    for ($i = 0; $i -lt 60; $i++) {
        if ($ServerProcess.HasExited) {
            throw "Backend exited early. Inspect $ErrLog"
        }
        try {
            $null = Invoke-RestMethod -Uri "$BaseUrl/" -TimeoutSec 2
            $Ready = $true
            break
        }
        catch { Start-Sleep -Seconds 2 }
    }
    if (-not $Ready) { throw "Backend did not become ready. Inspect $ErrLog" }

    Write-Host "[5/6] Running REST guardrail and checkout smoke tests..."
    python scripts/smoke_test.py --base-url $BaseUrl
    if ($LASTEXITCODE -ne 0) { throw "REST smoke tests failed." }

    Write-Host "[6/6] Running authenticated MCP Streamable HTTP smoke tests..."
    python scripts/mcp_smoke_test.py --url $McpUrl --base-url $BaseUrl
    if ($LASTEXITCODE -ne 0) { throw "MCP smoke tests failed." }

    if ($RunEvals) {
        Write-Host "Running 25 sample-intent evaluations. This uses Gemini API quota and may take several minutes..." -ForegroundColor Yellow
        python evaluations/evaluate.py --limit 25 --delay 2
        if ($LASTEXITCODE -ne 0) { throw "Sample-intent evaluation failed." }
    }

    Write-Host "All selected local checks completed. Review logs and evaluation reports; external deployment/client checks remain separate." -ForegroundColor Green
}
finally {
    if ($ServerProcess -and -not $ServerProcess.HasExited) {
        Stop-Process -Id $ServerProcess.Id -Force
    }
    Remove-Item Env:\MCP_URL -ErrorAction SilentlyContinue
    Remove-Item Env:\TWIGGY_API_BASE_URL -ErrorAction SilentlyContinue
}
