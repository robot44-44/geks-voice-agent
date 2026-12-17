"""Графический интерфейс Гекса на Tkinter (без дополнительных зависимостей)."""
import math
import queue
import threading
import time
import tkinter as tk
from tkinter import font, messagebox, scrolledtext, ttk

import agent
import bootstrap
import config

BG = "#0e0e13"
PANEL = "#181820"
ACCENT = "#8b5cf6"
CYAN = "#22d3ee"
TEXT = "#e5e7eb"
MUTED = "#8b8b9c"

STATE_COLORS = {
    "idle": "#6d5cf6",
    "listening": "#22d3ee",
    "thinking": "#fbbf24",
    "acting": "#fb7185",
    "speaking": "#a78bfa",
}
STATE_TEXT = {
    "idle": "ожидание",
    "listening": "слушаю…",
    "thinking": "думаю…",
    "acting": "делаю ход…",
    "speaking": "говорю…",
}


class GeksApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("ГЕКС — голосовой помощник")
        self.root.geometry("820x640")
        self.root.minsize(620, 480)
        self.root.configure(bg=BG)
        self.phase = 0.0
        self.last_state = ""

        self._build_header()
        self._build_chat()
        self._build_controls()
        self._build_status()

        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        self.poll()

    # ---------- построение окна ----------
    def _build_header(self):
        head = tk.Canvas(self.root, height=104, bg=BG, highlightthickness=0)
        head.pack(fill=tk.X)
        self.head = head

        # градиент
        for i in range(104):
            k = i / 104
            r = int(14 + 40 * k)
            g = int(14 + 20 * k)
            b = int(19 + 70 * k)
            head.create_rectangle(0, i, 2000, i + 1, fill=f"#{r:02x}{g:02x}{b:02x}", outline="")

        big = font.Font(family="Segoe UI", size=26, weight="bold")
        small = font.Font(family="Segoe UI", size=10)
        head.create_text(112, 38, text="ГЕКС", font=big, fill="#ffffff", anchor=tk.W)
        head.create_text(
            114, 72,
            text="локальный голосовой помощник  ·  пошаговые стратегии",
            font=small, fill="#b9a7e8", anchor=tk.W,
        )

        # пульсирующий орб
        self.orb_glow = head.create_oval(0, 0, 1, 1, fill="", outline="")
        self.orb = head.create_oval(0, 0, 1, 1, fill=ACCENT, outline="")
        self.orb_core = head.create_oval(0, 0, 1, 1, fill="#ffffff", outline="")
        self.orb_label = head.create_text(740, 52, text="ожидание", font=small, fill=MUTED, anchor=tk.E)

    def _build_chat(self):
        frame = tk.Frame(self.root, bg=PANEL, padx=2, pady=2)
        frame.pack(fill=tk.BOTH, expand=True, padx=14, pady=(8, 8))

        self.chat = scrolledtext.ScrolledText(
            frame, bg=PANEL, fg=TEXT, insertbackground=TEXT,
            font=("Consolas", 10), wrap=tk.WORD,
            borderwidth=0, highlightthickness=0, padx=14, pady=12,
        )
        self.chat.pack(fill=tk.BOTH, expand=True)
        self.chat.config(state=tk.DISABLED)
        self.chat.tag_config("user", foreground=CYAN)
        self.chat.tag_config("assistant", foreground="#c4b5fd", font=("Consolas", 10, "bold"))
        self.chat.tag_config("log", foreground="#71717a", font=("Consolas", 9))
        self.chat.tag_config("system", foreground="#fbbf24")

        self._append("system", "Гекс готов. Скажи «Гекс, подмени» или нажми кнопку ниже.")

    def _build_controls(self):
        bar = tk.Frame(self.root, bg=BG)
        bar.pack(fill=tk.X, padx=14, pady=(0, 8))

        self.entry = tk.Entry(
            bar, bg=PANEL, fg=TEXT, insertbackground=TEXT,
            font=("Segoe UI", 11), relief=tk.FLAT, bd=0,
        )
        self.entry.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=9, padx=(0, 8))
        self.entry.bind("<Return>", lambda e: self.send_text())
        self.entry.focus_set()

        send = tk.Button(bar, text="Отправить", command=self.send_text,
                         bg=ACCENT, fg="white", activebackground="#7c3aed",
                         relief=tk.FLAT, font=("Segoe UI", 10, "bold"), padx=14)
        send.pack(side=tk.LEFT, padx=(0, 8))

        buttons = tk.Frame(self.root, bg=BG)
        buttons.pack(fill=tk.X, padx=14, pady=(0, 10))

        def btn(text, cmd, color="#25252f"):
            b = tk.Button(buttons, text=text, command=cmd, bg=color, fg=TEXT,
                          activebackground="#32323f", relief=tk.FLAT,
                          font=("Segoe UI", 10), padx=12, pady=6)
            b.pack(side=tk.LEFT, padx=(0, 6))
            return b

        btn("▶  Сделать ход", lambda: self.command("ходи"), ACCENT)
        btn("💡  Посоветуй", lambda: self.command("посоветуй"))
        btn("⏹  Стоп", self.stop, "#b91c1c")
        self.mic_btn = btn("🎤  Микрофон: вкл", self.toggle_mic)
        btn("↙  В трей", self.hide)

    def _build_status(self):
        self.status = tk.Label(
            self.root, text="", bg=BG, fg=MUTED,
            font=("Segoe UI", 9), anchor=tk.W,
        )
        self.status.pack(fill=tk.X, padx=16, pady=(0, 10))

    # ---------- helpers ----------
    def _append(self, tag: str, text: str):
        self.chat.config(state=tk.NORMAL)
        prefix = {
            "user": "Ты: ",
            "assistant": "Гекс: ",
            "log": "· ",
            "system": "◆ ",
        }.get(tag, "")
        self.chat.insert(tk.END, prefix + str(text).replace("\n", " ") + "\n", tag)
        self.chat.see(tk.END)
        self.chat.config(state=tk.DISABLED)

    def send_text(self):
        text = self.entry.get().strip()
        if not text:
            return
        self.entry.delete(0, tk.END)
        self._append("user", text)
        agent.ui_commands.put(text)

    def command(self, text: str):
        self._append("user", text)
        agent.ui_commands.put(text)

    def stop(self):
        agent.ui_commands.put("exit")
        self._append("system", "Остановка…")

    def toggle_mic(self):
        agent.ui_commands.put("mic_toggle")

    def hide(self):
        self.root.withdraw()

    def on_close(self):
        try:
            config.STOP_FLAG.touch()
        except Exception:
            pass
        self.root.destroy()

    # ---------- event loop ----------
    def poll(self):
        while True:
            try:
                kind, value = agent.events.get_nowait()
            except queue.Empty:
                break
            if kind == "user":
                self._append("user", value)
            elif kind == "assistant":
                self._append("assistant", value)
            elif kind == "log":
                low = value.lower()
                if any(x in low for x in ("ошибк", "цикл", "прерв", "посторонн", "лимит", "шаг ")):
                    self._append("log", value)
            elif kind == "state":
                self.last_state = value
            elif kind == "mic":
                self.mic_btn.config(
                    text="🎤  Микрофон: " + ("вкл" if value else "выкл")
                )

        # анимация орба
        self.phase += 0.09
        pulse = (math.sin(self.phase) + 1) / 2
        color = STATE_COLORS.get(agent.state, ACCENT)
        cx, cy = 742, 52
        r = 12 + pulse * 3
        self.head.coords(self.orb_glow, cx - r - 10, cy - r - 10, cx + r + 10, cy + r + 10)
        self.head.itemconfig(self.orb_glow, outline=color, width=2)
        self.head.coords(self.orb, cx - r, cy - r, cx + r, cy + r)
        self.head.itemconfig(self.orb, fill=color)
        self.head.coords(self.orb_core, cx - 4, cy - 4, cx + 4, cy + 4)
        self.head.itemconfig(self.orb_label, text=STATE_TEXT.get(agent.state, agent.state), fill=color)

        self.status.config(
            text=f"модель: {config.MODEL}   ·   состояние: {STATE_TEXT.get(agent.state, agent.state)}   ·   F9 — аварийный стоп   ·   папка: {config.ROOT}"
        )
        self.root.after(90, self.poll)


def run_gui(args=None):
    """Готовит окружение, запускает агента в фоне и открывает окно."""
    args = args or []
    root = tk.Tk()
    app = GeksApp(root)  # noqa: F841

    def report(msg):
        agent.events.put(("log", str(msg)))

    def ask(title, message):
        answer = {}
        done = threading.Event()

        def show():
            answer["ok"] = messagebox.askyesno(title, message)
            done.set()

        root.after(0, show)
        done.wait(180)
        return answer.get("ok", False)

    def worker():
        try:
            ready = bootstrap.ensure_ready(report, ask)
            if not ready:
                report("Подготовка прервана — часть функций может не работать")
            agent.main()
        except Exception as exc:
            agent.events.put(("system", f"Ошибка агента: {exc}"))

    threading.Thread(target=worker, daemon=True).start()
    root.mainloop()
