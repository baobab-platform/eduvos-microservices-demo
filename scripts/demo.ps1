param(
    [ValidateSet('Quick', 'Full', 'Preflight', 'Evidence')]
    [string]$Mode = 'Quick',
    [string]$EvidencePath,
    [switch]$Prepared
)
if ($Mode -eq 'Evidence' -and -not $EvidencePath) {
    throw 'Specify -EvidencePath when using Evidence mode.'
}
if ($EvidencePath) {
    $EvidencePath = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($EvidencePath)
}
Add-Type -AssemblyName System.Net.Http
$ErrorActionPreference = 'Stop'
$root = Resolve-Path (Join-Path $PSScriptRoot '..')
$script:HttpClient = [System.Net.Http.HttpClient]::new()
$script:InventoryStopped = $false
$script:DelayChanged = $false
$script:HttpClient.Timeout = [TimeSpan]::FromSeconds(30)
$script:PreviousEnvironment = @{}

function Assert-Equal {
    param($Actual, $Expected, [string]$Message)
    if ($Actual -ne $Expected) {
        throw "$Message (expected '$Expected', received '$Actual')"
    }
    Write-Host "[PASS] $Message"
}

function Invoke-LabRequest {
    param([string]$Method, [string]$Uri, [object]$Payload = $null)
    $request = [System.Net.Http.HttpRequestMessage]::new(
        [System.Net.Http.HttpMethod]::new($Method), $Uri
    )
    if ($null -ne $Payload) {
        $json = ConvertTo-Json -InputObject $Payload -Compress
        $request.Content = [System.Net.Http.StringContent]::new(
            $json, [System.Text.Encoding]::UTF8, 'application/json'
        )
    }
    $response = $script:HttpClient.SendAsync($request).GetAwaiter().GetResult()
    $text = $response.Content.ReadAsStringAsync().GetAwaiter().GetResult()
    $body = if ($text) { $text | ConvertFrom-Json } else { $null }
    $traceId = ''
    try { $traceId = $response.Headers.GetValues('X-Trace-Id')[0] } catch { }
    $result = [pscustomobject]@{
        Status = [int]$response.StatusCode
        Body = $body
        TraceId = $traceId
    }
    $response.Dispose()
    $request.Dispose()
    return $result
}

function Invoke-Compose {
    param([string[]]$Arguments)
    & docker compose @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "docker compose $($Arguments -join ' ') failed with exit code $LASTEXITCODE"
    }
}

Push-Location $root
try {
    $ordersPort = if ($env:ORDERS_HOST_PORT) { $env:ORDERS_HOST_PORT } else { '8000' }
    $inventoryPort = if ($env:INVENTORY_HOST_PORT) { $env:INVENTORY_HOST_PORT } else { '8001' }
    $ordersBase = "http://127.0.0.1:$ordersPort"
    $inventoryBase = "http://127.0.0.1:$inventoryPort"
    if ($Mode -eq 'Preflight' -or -not $Prepared) {
        Invoke-Compose @('version')
        Invoke-Compose @('config', '--quiet')
    }
    if ($Mode -eq 'Preflight') {
        Assert-Equal (Invoke-LabRequest 'GET' "$ordersBase/health").Status 200 'Orders HTTP connectivity'
        Assert-Equal (Invoke-LabRequest 'GET' "$inventoryBase/health").Status 200 'Inventory HTTP connectivity'
        return
    }
    foreach ($name in @('DEPENDENCY_TIMEOUT_SECONDS', 'RESPONSE_DELAY_SECONDS')) {
        $script:PreviousEnvironment[$name] = [Environment]::GetEnvironmentVariable($name, 'Process')
    }
    $env:DEPENDENCY_TIMEOUT_SECONDS = '0.35'
    $env:RESPONSE_DELAY_SECONDS = '0'

    if (-not $Prepared) {
        Write-Host 'Starting TradeLab with the default demonstration settings; volumes are preserved.'
        Invoke-Compose @('up', '-d', '--build', '--force-recreate', '--wait')
    }
    $elapsed = [Diagnostics.Stopwatch]::StartNew()

    $health = Invoke-LabRequest 'GET' "$ordersBase/health"
    Assert-Equal $health.Body.status 'up' 'Orders is healthy'
    $before = Invoke-LabRequest 'GET' "$inventoryBase/stock/COFFEE"
    Assert-Equal $before.Status 200 'Inventory stock endpoint is available'
    $initialStock = [int]$before.Body.available
    $requiredStock = if ($Mode -eq 'Quick') { 5 } else { 7 }
    if ($initialStock -lt $requiredStock) {
        throw "The demonstration needs $requiredStock COFFEE units; currently available: $initialStock"
    }

    $suffix = [guid]::NewGuid().ToString('N').Substring(0, 10)
    $firstId = "tl-$suffix-first"
    $pendingId = "tl-$suffix-recovery"
    $firstPayload = @{ sku = 'COFFEE'; quantity = 2 }
    $first = Invoke-LabRequest 'POST' "$ordersBase/orders/$firstId" $firstPayload
    Assert-Equal $first.Status 200 'First order returns HTTP 200'
    Assert-Equal $first.Body.status 'CONFIRMED' 'First order is confirmed'
    $afterFirst = [int](Invoke-LabRequest 'GET' "$inventoryBase/stock/COFFEE").Body.available
    Assert-Equal $afterFirst ($initialStock - 2) 'First order deducts two units'

    $duplicate = Invoke-LabRequest 'POST' "$ordersBase/orders/$firstId" $firstPayload
    Assert-Equal $duplicate.Body.status 'CONFIRMED' 'Identical request replay remains confirmed'
    $afterDuplicate = [int](Invoke-LabRequest 'GET' "$inventoryBase/stock/COFFEE").Body.available
    Assert-Equal $afterDuplicate $afterFirst 'Duplicate replay causes no additional stock deduction'

    Invoke-Compose @('stop', 'inventory')
    $script:InventoryStopped = $true
    $pending = Invoke-LabRequest 'POST' "$ordersBase/orders/$pendingId" @{ sku = 'COFFEE'; quantity = 3 }
    Assert-Equal $pending.Status 202 'Order during Inventory outage returns HTTP 202'
    Assert-Equal $pending.Body.status 'PENDING' 'Order is durably left pending'
    $ordersHealth = Invoke-LabRequest 'GET' "$ordersBase/health"
    Assert-Equal $ordersHealth.Body.status 'up' 'Orders remains healthy during Inventory outage'

    Invoke-Compose @('up', '-d', '--wait', 'inventory')
    $script:InventoryStopped = $false
    $replayed = Invoke-LabRequest 'POST' "$ordersBase/orders/$pendingId" @{
        sku = 'COFFEE'; quantity = 3
    }
    Assert-Equal $replayed.Body.status 'CONFIRMED' 'Manual replay confirms the pending order after recovery'
    $finalStock = [int](Invoke-LabRequest 'GET' "$inventoryBase/stock/COFFEE").Body.available
    Assert-Equal $finalStock ($initialStock - 5) 'Exactly five units are deducted across two distinct orders'

    $evidence = [ordered]@{
        timestamp = [DateTimeOffset]::UtcNow.ToString('o')
        success_id = $firstId
        recovery_id = $pendingId
        initial_stock = $initialStock
        first_stock = $afterFirst
        duplicate_stock = $afterDuplicate
        outage_status = $pending.Status
        recovery_status = $replayed.Body.status
        recovery_stock = $finalStock
        first_trace = $first.TraceId
        recovery_trace = $replayed.TraceId
    }
    if ($Mode -ne 'Quick') {
        $ambiguousId = "tl-$suffix-timeout"
        $env:RESPONSE_DELAY_SECONDS = '1.5'
        $script:DelayChanged = $true
        Invoke-Compose @('up', '-d', '--force-recreate', '--wait', 'inventory')
        $ambiguous = Invoke-LabRequest 'POST' "$ordersBase/orders/$ambiguousId" $firstPayload
        Assert-Equal $ambiguous.Status 202 'Post-commit timeout returns HTTP 202'
        Assert-Equal $ambiguous.Body.status 'PENDING' 'Ambiguous order remains pending'
        $committedStock = [int](Invoke-LabRequest 'GET' "$inventoryBase/stock/COFFEE").Body.available
        Assert-Equal $committedStock ($finalStock - 2) 'Inventory already committed the deduction'
        $env:RESPONSE_DELAY_SECONDS = '0'
        Invoke-Compose @('up', '-d', '--force-recreate', '--wait', 'inventory')
        $script:DelayChanged = $false
        $resolved = Invoke-LabRequest 'POST' "$ordersBase/orders/$ambiguousId" $firstPayload
        Assert-Equal $resolved.Body.status 'CONFIRMED' 'Replay retrieves the durable reservation outcome'
        $resolvedStock = [int](Invoke-LabRequest 'GET' "$inventoryBase/stock/COFFEE").Body.available
        Assert-Equal $resolvedStock $committedStock 'Timeout replay causes no additional stock deduction'
        $evidence['timeout_id'] = $ambiguousId
        $evidence['timeout_http_status'] = $ambiguous.Status
        $evidence['post_commit_stock'] = $committedStock
        $evidence['timeout_replay_stock'] = $resolvedStock
        $evidence['timeout_trace'] = $ambiguous.TraceId
        $evidence['timeout_replay_trace'] = $resolved.TraceId
        $finalStock = $resolvedStock
    }
    $evidence['experiment_seconds'] = [Math]::Round($elapsed.Elapsed.TotalSeconds, 2)
    Write-Host "Experiment elapsed time: $($evidence['experiment_seconds']) seconds"
    if ($EvidencePath) {
        $evidence | ConvertTo-Json | Set-Content -LiteralPath $EvidencePath -Encoding utf8
    }

    Write-Host "[PASS] Duplicate effects: 0"
    Write-Host "[PASS] Stock: $initialStock -> $finalStock"
    Write-Host "[PASS] First request trace: $($first.TraceId)"
    Write-Host "[PASS] Recovery replay trace: $($replayed.TraceId)"
    Write-Host 'Demo complete. Reconciliation was initiated by this script replay, not by a background worker.'
}
finally {
    if ($script:DelayChanged) {
        $env:RESPONSE_DELAY_SECONDS = '0'
        & docker compose up -d --force-recreate --wait inventory
        if ($LASTEXITCODE -ne 0) { Write-Warning 'Inventory delay could not be reset.' }
    }
    if ($script:InventoryStopped) {
        Write-Warning 'Restoring Inventory after interrupted demonstration.'
        & docker compose up -d --wait inventory
        if ($LASTEXITCODE -ne 0) { Write-Warning 'Inventory did not restart; run docker compose up -d --wait inventory.' }
    }
    foreach ($name in $script:PreviousEnvironment.Keys) {
        [Environment]::SetEnvironmentVariable($name, $script:PreviousEnvironment[$name], 'Process')
    }
    $script:HttpClient.Dispose()
    Pop-Location
}
