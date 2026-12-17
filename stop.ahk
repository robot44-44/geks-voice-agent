#Requires AutoHotkey v2.0
#Persistent

; Аварийный останов: Гекс проверяет этот флаг на каждом шаге хода.
F12:: {
    FileAppend "stop`n", "D:\openProject\geks\stop.flag"
    TrayTip "Гекс", "Стоп. Управление возвращено вам.", 3
}
