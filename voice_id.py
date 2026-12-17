"""Простая биометрия голоса: MFCC-отпечаток по 3-4 фразам.

Это не строгая защита, а «память голоса»: ассистент не реагирует на
посторонние голоса и на звук телевизора.
"""
import numpy as np
from scipy.fftpack import dct

import config

SR = config.SAMPLE_RATE
N_FFT = 512
HOP = 160
N_MELS = 32
N_MFCC = 24


def _hz_to_mel(hz):
    return 2595.0 * np.log10(1.0 + hz / 700.0)


def _mel_to_hz(mel):
    return 700.0 * (10.0 ** (mel / 2595.0) - 1.0)


def _mel_bank():
    n_freq = N_FFT // 2 + 1
    mel_min, mel_max = _hz_to_mel(50), _hz_to_mel(SR / 2 - 50)
    points = np.linspace(mel_min, mel_max, N_MELS + 2)
    hz = _mel_to_hz(points)
    bins = np.floor((N_FFT + 1) * hz / SR).astype(int)
    bank = np.zeros((N_MELS, n_freq), dtype=np.float32)
    for m in range(1, N_MELS + 1):
        left, center, right = bins[m - 1], bins[m], bins[m + 1]
        for k in range(left, center):
            if center > left:
                bank[m - 1, k] = (k - left) / (center - left)
        for k in range(center, right):
            if right > center:
                bank[m - 1, k] = (right - k) / (right - center)
    return bank


BANK = _mel_bank()


def embed(audio: np.ndarray) -> np.ndarray:
    x = np.asarray(audio, dtype=np.float32).reshape(-1)
    if len(x) < SR // 4:
        return np.zeros(N_MFCC * 2, dtype=np.float32)

    # Предискажение + кадры 25 мс / шаг 10 мс
    x = np.concatenate(([x[0]], x[1:] - 0.97 * x[:-1]))
    count = 1 + (len(x) - N_FFT) // HOP
    if count <= 0:
        return np.zeros(N_MFCC * 2, dtype=np.float32)
    idx = np.arange(N_FFT)[None, :] + HOP * np.arange(count)[:, None]
    frames = x[idx] * np.hanning(N_FFT)[None, :]

    power = np.abs(np.fft.rfft(frames, n=N_FFT, axis=1)) ** 2
    energy = power.sum(axis=1)
    mel = np.log(np.maximum(power @ BANK.T, 1e-10))

    cept = dct(mel, type=2, n=N_MFCC, axis=1, norm="ortho")
    keep = energy > np.percentile(energy, 25)
    cept = cept[keep] if keep.sum() > 3 else cept

    feat = np.concatenate((cept.mean(axis=0), cept.std(axis=0))).astype(np.float32)
    norm = np.linalg.norm(feat)
    return feat / norm if norm > 1e-8 else feat


def cosine(a: np.ndarray, b: np.ndarray) -> float:
    denom = np.linalg.norm(a) * np.linalg.norm(b)
    if denom < 1e-8:
        return 0.0
    return float(np.dot(a, b) / denom)


def has_profile() -> bool:
    return config.VOICE_REF.exists()


def enroll(samples):
    vecs = [embed(s) for s in samples if s is not None]
    if not vecs:
        return False
    ref = np.mean(vecs, axis=0)
    ref = ref / (np.linalg.norm(ref) + 1e-8)
    np.save(config.VOICE_REF, ref.astype(np.float32))
    return True


def verify(audio: np.ndarray) -> bool:
    if not has_profile():
        return True
    ref = np.load(config.VOICE_REF)
    return cosine(embed(audio), ref) >= config.VOICE_MATCH_THRESHOLD
