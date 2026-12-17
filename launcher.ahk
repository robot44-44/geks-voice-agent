#Requires AutoHotkey v2.0

; Маленький лаунчер: запускает Гекса из папки, где лежит этот .exe.
; Нужны установленные Python-зависимости (.venv) и Ollama с моделью.

base := A_ScriptDir
EnvSet "OLLAMA_MODELS", base "\models"
EnvSet "OLLAMA_LLM_LIBRARY", "cpu"
EnvSet "CUDA_VISIBLE_DEVICES", "-1"

; Хоткей аварийного стопа
stopExe := base "\geks-stop.exe"
if FileExist(stopExe)
    Run """" stopExe """"

pythonExe := base "\.venv\Scripts\python.exe"
if !FileExist(pythonExe) {
    MsgBox "Не найден " pythonExe "`n`nСначала выполни установку из README.", "Гекс"
    ExitApp
}

Run """" pythonExe """ """ base "\agent.py""", base
