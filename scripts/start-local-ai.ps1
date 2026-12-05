param(
    [string]$Model = "data/local-ai/Qwen3.5-4B-Q4_K_M.gguf",
    [string]$Runtime = "data/local-ai/runtime/llama-server.exe",
    [string]$Cuda = "data/local-ai/cuda",
    [int]$Port = 18080
)

$ErrorActionPreference = "Stop"
$repository = Split-Path -Parent $PSScriptRoot
Set-Location $repository
$modelPath = (Resolve-Path -LiteralPath $Model).Path
$runtimePath = (Resolve-Path -LiteralPath $Runtime).Path
$cudaPath = (Resolve-Path -LiteralPath $Cuda).Path
$settings = & (Join-Path $repository ".venv/Scripts/python.exe") -c "from app.core.config import get_settings; import json; s=get_settings(); print(json.dumps({'key':s.ai_api_key,'model':s.ai_model}))" | ConvertFrom-Json
if ($settings.key -notmatch '^[A-Za-z0-9_-]+$' -or $settings.model -notmatch '^[A-Za-z0-9._/-]+$') {
    throw "请配置不含空格的 YUELANE_AI_API_KEY 和 YUELANE_AI_MODEL。"
}
if (Get-NetTCPConnection -LocalAddress 127.0.0.1 -LocalPort $Port -State Listen -ErrorAction SilentlyContinue) {
    throw "端口 $Port 已有服务监听。"
}
$env:PATH = $cudaPath + ";" + $env:PATH
$log = Join-Path $repository "data/local-ai/server.log"
$output = Join-Path $repository "data/local-ai/server.out"
$process = Start-Process -FilePath $runtimePath -ArgumentList @(
    "--model", ('"' + $modelPath + '"'), "--alias", $settings.model,
    "--host", "127.0.0.1", "--port", "$Port", "--ctx-size", "8192", "--parallel", "1",
    "--n-gpu-layers", "99", "--jinja", "--reasoning-budget", "0", "--api-key", $settings.key
) -WindowStyle Hidden -RedirectStandardError $log -RedirectStandardOutput $output -PassThru
Write-Output "本地 AI 服务已启动（进程 $($process.Id)），日志位于 data/local-ai/server.log。"
