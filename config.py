import sys
from pathlib import Path

if getattr(sys, "frozen", False):
    # В собранном .exe всё хранится рядом с исполняемым файлом
    ROOT = Path(sys.executable).resolve().parent
else:
    ROOT = Path(__file__).resolve().parent

# --- Обращение к ассистенту ---
NAME = "Гекс"
WAKE_WORDS = ("гекс", "гек", "джекс", "текс")

# --- Уши ---
SAMPLE_RATE = 16000
INPUT_DEVICE = None          # None = устройство по умолчанию
VOICE_THRESHOLD = 0.012      # порог начала речи (RMS)
VOICE_TAIL = 0.7             # секунд тишины до конца фразы
MAX_PHRASE_SEC = 9.0
ENROLL_PHRASES = 4
VOICE_MATCH_THRESHOLD = 0.65 # порог сходства голоса (0..1)
VOICE_CHECK = True           # можно выключить, если свой голос не проходит

# --- Мозг ---
OLLAMA_URL = "http://127.0.0.1:11434/api/generate"
MODEL = "qwen2.5vl:3b"
MODEL_TIMEOUT = 240

# --- Глаза ---
IMAGE_MAX_W = 800
IMAGE_MAX_H = 450
JPEG_QUALITY = 72

# --- Руки ---
MAX_ACTIONS_PER_TURN = 12
MAX_TURN_SECONDS = 180
ACTION_DELAY = 0.55
BLOCKED_KEYS = {"win", "alt+f4", "ctrl+alt+del", "shift+ctrl+esc", "f11"}

# --- Голос ---
TTS_VOICE = "ru-RU-SvetlanaNeural"

# --- Пути ---
MODELS_DIR = ROOT / "models"
WHISPER_DIR = MODELS_DIR / "whisper"
GAMES_DIR = ROOT / "games"
LOGS_DIR = ROOT / "logs"
VOICE_REF = ROOT / "voice_ref.npy"
STOP_FLAG = ROOT / "stop.flag"

for _d in (MODELS_DIR, WHISPER_DIR, GAMES_DIR, LOGS_DIR):
    _d.mkdir(parents=True, exist_ok=True)
