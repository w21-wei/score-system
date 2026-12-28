# 重启本地成绩系统服务器（开发用一键脚本）。
# 用法：powershell -ExecutionPolicy Bypass -File restart-server.ps1 [-RebuildFrontend]
#
# 背景（2026-12-28 立项）：Flask debug 的 watchdog 在切分支/杀进程时会自旋重载，
# 偶发"端口半死"甚至两代服务器并存（考古 PID 才能收场）；起服还可能撞上
# Neon 抖动（DNS/连接失败）当场阵亡。本脚本把"杀干净 → （可选建 dist）→ 起服 →
# 探活三连"固化成一键操作，失败时给出最常见原因提示。
#
# 安全红线：绝不无差别 Stop-Process python*——那会误杀测试进程（摔过两次）。
# 这里只按命令行精确匹配 server.py 的 python 进程。
# 已知局限：如果同时开着别的项目的 server.py，也会被一并杀掉。
param(
    [switch]$RebuildFrontend   # 前端有改动时顺带重建 dist
)
$ErrorActionPreference = "Continue"
$root = $PSScriptRoot
$port = 5000

Write-Host "[1/4] 杀掉旧的本项目服务器进程（按命令行精确匹配 server.py）"
$killed = 0
Get-CimInstance Win32_Process -Filter "Name = 'python.exe'" | ForEach-Object {
    if ($_.CommandLine -like "*server.py*") {
        Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue
        $killed++
    }
}
Write-Host "    已终止 $killed 个旧进程"

if ($RebuildFrontend) {
    Write-Host "[2/4] 重建前端 dist"
    Push-Location (Join-Path $root "frontend")
    npm run build
    Pop-Location
} else {
    Write-Host "[2/4] 跳过前端构建（加 -RebuildFrontend 可顺带重建）"
}

Write-Host "[3/4] 启动服务器（独立进程，本脚本退出后继续运行）"
Start-Process -FilePath "cmd.exe" -ArgumentList "/c python -X utf8 server.py" `
    -WorkingDirectory $root -WindowStyle Hidden

Write-Host "[4/4] 探活三连（最多等 40 秒；起服要连 Neon，慢一点正常）"
$deadline = (Get-Date).AddSeconds(40)
$frontOk = $false; $apiOk = $false; $bigOk = $false
do {
    Start-Sleep -Seconds 2
    # 前端：200 或 401（门卫拦无凭据）都算"活着"——改过密码也不会误报
    try {
        $r = Invoke-WebRequest -Uri "http://127.0.0.1:$port/" -UseBasicParsing -TimeoutSec 5
        $frontOk = ($r.StatusCode -eq 200)
    } catch {
        $frontOk = ($_.Exception.Response.StatusCode.value__ -eq 401)
    }
    # 无凭据 API：必须 401——门卫真在门口查证件
    try {
        Invoke-WebRequest -Uri "http://127.0.0.1:$port/api/students" -UseBasicParsing -TimeoutSec 5 | Out-Null
        $apiOk = $false   # 无凭据居然 200 = 门卫失效，算不健康
    } catch {
        $apiOk = ($_.Exception.Response.StatusCode.value__ -eq 401)
    }
    # 公开大屏：免登录必须 200
    try {
        $b = Invoke-WebRequest -Uri "http://127.0.0.1:$port/bigscreen" -UseBasicParsing -TimeoutSec 5
        $bigOk = ($b.StatusCode -eq 200)
    } catch { $bigOk = $false }
} until (($frontOk -and $apiOk -and $bigOk) -or ((Get-Date) -gt $deadline))

if ($frontOk -and $apiOk -and $bigOk) {
    Write-Host "OK 服务器就绪：前端有响应 / 无凭据 API 401（门卫在岗）/ 公开大屏 200"
    exit 0
}
Write-Host "FAIL 服务器未就绪（front=$frontOk api401=$apiOk bigscreen=$bigOk）"
Write-Host "     最常见原因：Neon 抖动（DNS 解析失败/连接被掐）——直接重跑本脚本再试一次。"
exit 1
