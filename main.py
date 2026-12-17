"""Точка входа для собранного .exe (PyInstaller)."""
import os
import sys
from pathlib import Path

root = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent

# На старых GPU Ollama падает с ошибкой PTX — принудительно CPU.
os.environ.setdefault("OLLAMA_MODELS", str(root / "models"))
os.environ.setdefault("OLLAMA_LLM_LIBRARY", "cpu")
os.environ.setdefault("CUDA_VISIBLE_DEVICES", "-1")
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
os.environ.setdefault("HF_HUB_DISABLE_XET", "1")

import agent  # noqa: E402

if __name__ == "__main__":
    agent.main()
