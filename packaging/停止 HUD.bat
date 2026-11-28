@echo off
powershell -NoProfile -ExecutionPolicy Bypass -Command "try { Invoke-RestMethod 'http://127.0.0.1:8765/api/quit' -Method Post -TimeoutSec 2 | Out-Null } catch {}; Start-Sleep -Milliseconds 500; Get-Process EndfieldHUD -ErrorAction SilentlyContinue | Stop-Process -Force"
