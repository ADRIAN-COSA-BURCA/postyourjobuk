$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RootDir = Split-Path -Parent $ScriptDir
$ComposeFile = Join-Path $ScriptDir "docker-compose.test.yml"

Write-Host "========================================================================"
Write-Host "  PostYourJobUK — Isolated Automated Test Suite (AT01-AT24)"
Write-Host "========================================================================"
Write-Host "Started (UTC): $((Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ'))"

try {
    Write-Host "`n>>> [Setup] Building & starting isolated test-db + test-web containers..."
    docker compose -f $ComposeFile up -d --build
    if ($LASTEXITCODE -ne 0) { throw "Docker compose up failed" }

    Write-Host ">>> [Setup] Waiting for test-web (http://127.0.0.1:18080/api/health)..."
    $healthy = $false
    for ($i = 1; $i -le 30; $i++) {
        try {
            $r = Invoke-WebRequest -Uri "http://127.0.0.1:18080/api/health" -UseBasicParsing -TimeoutSec 2
            if ($r.StatusCode -eq 200) { $healthy = $true; break }
        } catch {}
        Start-Sleep -Seconds 1
    }
    if (-not $healthy) { throw "test-web did not become healthy within 30s" }
    Write-Host ">>> [Setup] test-web is healthy!"

    Write-Host "`n>>> [Layer 1] Running Python AI Pipeline & Grounding Gate (AT01-AT08)..."
    $sw1 = [System.Diagnostics.Stopwatch]::StartNew()
    python -m pytest (Join-Path $ScriptDir "python\test_ai_pipeline.py") -v
    $l1Exit = $LASTEXITCODE
    $sw1.Stop()

    Write-Host "`n>>> [Layer 2] Running PHPUnit Core, Security & Model Integration (AT09-AT18)..."
    $sw2 = [System.Diagnostics.Stopwatch]::StartNew()
    docker exec pyj_test_web phpunit --bootstrap /var/www/html/automated_tests/php/bootstrap_test.php /var/www/html/automated_tests/php/SecurityAndModelTest.php
    $l2Exit = $LASTEXITCODE
    $sw2.Stop()

    Write-Host "`n>>> [Layer 3A] Running HTTP REST API Security & BOLA Suite (AT19-AT23)..."
    $sw3 = [System.Diagnostics.Stopwatch]::StartNew()
    $env:TEST_WEB_URL = "http://127.0.0.1:18080"
    python -m pytest (Join-Path $ScriptDir "api\test_http_endpoints.py") -v
    $l3Exit = $LASTEXITCODE
    $sw3.Stop()

    Write-Host "`n>>> [Layer 3B] Running Client ES6 JS Syntax Verification (AT24)..."
    $sw4 = [System.Diagnostics.Stopwatch]::StartNew()
    $l4Exit = 0
    Get-ChildItem -Path (Join-Path $RootDir "client\assets\js\*.js") | ForEach-Object {
        node --check $_.FullName
        if ($LASTEXITCODE -ne 0) { $l4Exit = 1 }
        else { Write-Host "  PASS: $($_.Name)" }
    }
    $sw4.Stop()

    Write-Host "`n========================================================================"
    Write-Host ("  Layer 1 (pytest AT01-AT08) : exit={0} | duration={1:N2}s" -f $l1Exit, $sw1.Elapsed.TotalSeconds)
    Write-Host ("  Layer 2 (PHPUnit AT09-AT18): exit={0} | duration={1:N2}s" -f $l2Exit, $sw2.Elapsed.TotalSeconds)
    Write-Host ("  Layer 3A (HTTP AT19-AT23)  : exit={0} | duration={1:N2}s" -f $l3Exit, $sw3.Elapsed.TotalSeconds)
    Write-Host ("  Layer 3B (node AT24)       : exit={0} | duration={1:N2}s" -f $l4Exit, $sw4.Elapsed.TotalSeconds)
    if ($l1Exit -eq 0 -and $l2Exit -eq 0 -and $l3Exit -eq 0 -and $l4Exit -eq 0) {
        Write-Host "  OVERALL RESULT             : 24/24 AUTOMATED TESTS PASSED"
    } else {
        Write-Host "  OVERALL RESULT             : DEFECTS DETECTED (see layer output above)"
    }
    Write-Host "========================================================================"
} finally {
    Write-Host "`n>>> Tearing down isolated Docker test containers..."
    docker compose -f $ComposeFile down -v | Out-Null
}
