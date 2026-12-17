#Requires AutoHotkey v2.0

; Аварийный останов: Гекс проверяет этот флаг на каждом шаге хода.
F9:: {
    FileAppend "stop`n", A_ScriptDir "\stop.flag"
    TrayTip "Гекс", "Стоп. Управление возвращено вам.", 3
}
