"""Локальное распознавание речи через faster-whisper."""
import numpy as np

import config

_model = None


def get_model():
    global _model
    if _model is None:
        from faster_whisper import WhisperModel

        _model = WhisperModel(
            "base",
            device="cpu",
            compute_type="int8",
            download_root=str(config.WHISPER_DIR),
        )
    return _model


def transcribe(audio: np.ndarray) -> str:
    if audio is None or len(audio) == 0:
        return ""
    audio = np.asarray(audio, dtype=np.float32)
    peak = float(np.max(np.abs(audio))) if len(audio) else 0.0
    if peak > 1.0:
        audio = audio / peak
    segments, _info = get_model().transcribe(
        audio,
        language="ru",
        beam_size=1,
        vad_filter=False,
        condition_on_previous_text=False,
    )
    return " ".join(seg.text.strip() for seg in segments).strip()
