# Start the backup copy on this machine: Ollama (second model) + ResearchRoots (Gemini by default).
# Reached from the demo laptop over ZeroTier at http://<this machine's ZeroTier IP>:8000 (Basic auth from .env).
$ErrorActionPreference = "Stop"
$root = Split-Path $PSScriptRoot -Parent
$ollama = "$env:LOCALAPPDATA\Programs\Ollama\ollama.exe"

if (-not (Get-Process ollama -ErrorAction SilentlyContinue)) { Start-Process $ollama -ArgumentList "serve" -WindowStyle Hidden; Start-Sleep 2 }
$model = (Select-String -Path "$root\.env" -Pattern '^OLLAMA_MODEL=(.+)$').Matches.Groups[1].Value
# Load the model into GPU memory now, so the first switched question does not pay the load time.
# Same context size as the web app (agent/analysis.py), or Ollama reloads the model on the first question.
Invoke-RestMethod http://127.0.0.1:11434/api/generate -Method Post -Body (@{ model = $model; keep_alive = "2h"; options = @{ num_ctx = 16384 } } | ConvertTo-Json) | Out-Null
Write-Host "Ollama ready: $model"

$ip = (Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue | Where-Object { $_.InterfaceAlias -like "ZeroTier*" } | Select-Object -First 1).IPAddress
Write-Host "Backup site: http://127.0.0.1:8000  (demo laptop: http://${ip}:8000)"
Set-Location $root
& "$root\.venv\Scripts\python.exe" -m researchroots.app
