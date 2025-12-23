# Redis Quick Enable Script
# Usage: .\enable_redis.ps1

Write-Host "======================================================================"
Write-Host "  Redis Cache Enable Script" -ForegroundColor Cyan
Write-Host "======================================================================"
Write-Host ""

# 1. Check if Redis is installed
Write-Host "Step 1: Checking Redis installation..." -ForegroundColor Yellow

$redisFound = $false

# Check Memurai
if (Get-Service Memurai -ErrorAction SilentlyContinue) {
    Write-Host "[OK] Found Memurai service" -ForegroundColor Green
    $redisFound = $true
    $redisType = "Memurai"
    
    $service = Get-Service Memurai
    if ($service.Status -eq "Running") {
        Write-Host "     Status: Running" -ForegroundColor Green
    } else {
        Write-Host "     Status: Stopped, starting now..." -ForegroundColor Yellow
        Start-Service Memurai
        Start-Sleep -Seconds 2
        Write-Host "     [OK] Memurai started" -ForegroundColor Green
    }
}

# Check Docker Redis
if (-not $redisFound) {
    $dockerRedis = docker ps --filter "name=redis" --format "{{.Names}}" 2>$null
    if ($dockerRedis -eq "redis") {
        Write-Host "[OK] Found Docker Redis container" -ForegroundColor Green
        $redisFound = $true
        $redisType = "Docker"
        
        $status = docker inspect -f '{{.State.Status}}' redis 2>$null
        if ($status -eq "running") {
            Write-Host "     Status: Running" -ForegroundColor Green
        } else {
            Write-Host "     Status: Stopped, starting now..." -ForegroundColor Yellow
            docker start redis
            Start-Sleep -Seconds 2
            Write-Host "     [OK] Docker Redis started" -ForegroundColor Green
        }
    }
}

if (-not $redisFound) {
    Write-Host "[ERROR] Redis not found" -ForegroundColor Red
    Write-Host ""
    Write-Host "Please install Redis first:" -ForegroundColor Yellow
    Write-Host "  1. Memurai (Recommended): https://www.memurai.com/get-memurai" -ForegroundColor Cyan
    Write-Host "  2. Docker: docker run -d --name redis -p 6379:6379 redis" -ForegroundColor Cyan
    Write-Host ""
    Write-Host "See INSTALL_REDIS_WINDOWS.md for details" -ForegroundColor Yellow
    exit 1
}

# 2. Test Redis connection
Write-Host ""
Write-Host "Step 2: Testing Redis connection..." -ForegroundColor Yellow

$testResult = $false

if ($redisType -eq "Memurai") {
    $memuraiPath = "C:\Program Files\Memurai\memurai-cli.exe"
    if (Test-Path $memuraiPath) {
        $result = & $memuraiPath ping 2>$null
        if ($result -eq "PONG") {
            Write-Host "[OK] Redis connection test passed" -ForegroundColor Green
            $testResult = $true
        }
    }
} elseif ($redisType -eq "Docker") {
    $result = docker exec redis redis-cli ping 2>$null
    if ($result -eq "PONG") {
        Write-Host "[OK] Redis connection test passed" -ForegroundColor Green
        $testResult = $true
    }
}

if (-not $testResult) {
    Write-Host "[ERROR] Redis connection test failed" -ForegroundColor Red
    exit 1
}

# 3. Configure environment variables
Write-Host ""
Write-Host "Step 3: Configuring environment variables..." -ForegroundColor Yellow

$envFile = ".env"
$envExists = Test-Path $envFile

if ($envExists) {
    Write-Host "     Found existing .env file, updating..." -ForegroundColor Cyan
    
    $content = Get-Content $envFile -Raw
    
    if ($content -match "REDIS_ENABLED\s*=") {
        $content = $content -replace "REDIS_ENABLED\s*=\s*\w+", "REDIS_ENABLED=true"
        Write-Host "     [OK] Updated REDIS_ENABLED=true" -ForegroundColor Green
    } else {
        $content += "`nREDIS_ENABLED=true"
        Write-Host "     [OK] Added REDIS_ENABLED=true" -ForegroundColor Green
    }
    
    if ($content -notmatch "REDIS_HOST") {
        $content += "`nREDIS_HOST=localhost"
        Write-Host "     [OK] Added REDIS_HOST=localhost" -ForegroundColor Green
    }
    if ($content -notmatch "REDIS_PORT") {
        $content += "`nREDIS_PORT=6379"
        Write-Host "     [OK] Added REDIS_PORT=6379" -ForegroundColor Green
    }
    
    $content | Set-Content $envFile -NoNewline
    
} else {
    Write-Host "     Creating new .env file..." -ForegroundColor Cyan
    
    $newEnv = @"
# Redis Cache Configuration
REDIS_ENABLED=true
REDIS_HOST=localhost
REDIS_PORT=6379
REDIS_DB=0
REDIS_PASSWORD=

# Cache Expiration (seconds)
CACHE_JOBS_EXPIRE=300
CACHE_USER_EXPIRE=1800
CACHE_FAVORITES_EXPIRE=60
"@
    
    $newEnv | Set-Content $envFile
    Write-Host "     [OK] .env file created" -ForegroundColor Green
}

# 4. Verify configuration
Write-Host ""
Write-Host "Step 4: Verifying configuration..." -ForegroundColor Yellow

$config = Get-Content $envFile | Select-String "REDIS_"
Write-Host "     Current Redis config:" -ForegroundColor Cyan
foreach ($line in $config) {
    Write-Host "     $line" -ForegroundColor Gray
}

# 5. Done
Write-Host ""
Write-Host "======================================================================"
Write-Host "  [SUCCESS] Redis enabled successfully!" -ForegroundColor Green
Write-Host "======================================================================"
Write-Host ""

Write-Host "Next steps:" -ForegroundColor Yellow
Write-Host "  1. Restart your application" -ForegroundColor Cyan
Write-Host "     python start_server.py" -ForegroundColor White
Write-Host ""
Write-Host "  2. Test cache functionality" -ForegroundColor Cyan
Write-Host "     python test_cache.py" -ForegroundColor White
Write-Host ""
Write-Host "  3. Check Redis status" -ForegroundColor Cyan
if ($redisType -eq "Memurai") {
    Write-Host "     cd ""C:\Program Files\Memurai""" -ForegroundColor White
    Write-Host "     .\memurai-cli.exe INFO" -ForegroundColor White
} else {
    Write-Host "     docker exec -it redis redis-cli INFO" -ForegroundColor White
}
Write-Host ""
Write-Host "Documentation: INSTALL_REDIS_WINDOWS.md" -ForegroundColor Yellow
Write-Host ""

