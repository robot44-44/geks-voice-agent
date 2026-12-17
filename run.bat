@echo off
chcp 65001 >nul
cd /d "D:\openProject\geks"

rem --- Ollama: cpu-only (GTX 1050 Ti не поддерживает PTX из GPU-сборки) ---
set "OLLAMA_MODELS=D:\openProject\geks\models"
set "OLLAMA_LLM_LIBRARY=cpu"
set "CUDA_VISIBLE_DEVICES=-1"
set "HF_HUB_DISABLE_SYMLINKS_WARNING=1"
set "HF_HUB_DISABLE_XET=1"

rem --- Поднимаем сервер Ollama, если он не запущен ---
powershell -NoProfile -Command "try { Invoke-RestMethod 'http://127.0.0.1:11434/api/version' -TimeoutSec 3 | Out-Null } catch { Start-Process -FilePath 'C:\Users\ERNELLE PIDAROSSO\AppData\Local\Programs\Ollama\ollama.exe' -ArgumentList 'serve' -WindowStyle Hidden }"

rem --- Горячая клавиша аварийного стопа F12 ---
start "" "C:\Users\ERNELLE PIDAROSSO\AppData\Local\Programs\AutoHotkey\v2\AutoHotkey64.exe" "D:\openProject\geks\stop.ahk"

rem --- Сам ассистент ---
"D:\openProject\geks\.venv\Scripts\python.exe" "D:\openProject\geks\agent.py" %*
pause
