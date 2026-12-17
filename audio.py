"""Захват микрофона и простое VAD по громкости."""
import queue
import threading
import time

import numpy as np
import sounddevice as sd

import config


class Mic:
    def __init__(self, device=None, samplerate=None):
        self.samplerate = samplerate or config.SAMPLE_RATE
        self.device = device if device is not None else config.INPUT_DEVICE
        self.q = queue.Queue()
        self.enabled = True
        self._stream = None
        self._stop = threading.Event()

    def _callback(self, indata, frames, time_info, status):
        if self.enabled and not self._stop.is_set():
            self.q.put(indata.copy().reshape(-1))

    def start(self):
        block = int(self.samplerate * 0.05)
        self._stream = sd.InputStream(
            samplerate=self.samplerate,
            channels=1,
            dtype="float32",
            device=self.device,
            blocksize=block,
            callback=self._callback,
        )
        self._stream.start()

    def stop(self):
        self._stop.set()
        if self._stream is not None:
            self._stream.stop()
            self._stream.close()

    def clear(self):
        while True:
            try:
                self.q.get_nowait()
            except queue.Empty:
                break

    def set_enabled(self, value: bool):
        self.enabled = value
        if not value:
            self.clear()

    def utterance(self, threshold=None, tail=None, max_sec=None):
        """Ждёт фразу. Возвращает float32-массив или None."""
        threshold = threshold or config.VOICE_THRESHOLD
        tail = tail or config.VOICE_TAIL
        max_sec = max_sec or config.MAX_PHRASE_SEC
        self.clear()

        buf = []
        started = False
        last_voice = time.time()
        begun = time.time()

        while not self._stop.is_set():
            try:
                block = self.q.get(timeout=0.2)
            except queue.Empty:
                if started and time.time() - last_voice > tail:
                    break
                continue

            rms = float(np.sqrt(np.mean(block ** 2)))
            if not started:
                if rms > threshold:
                    started = True
                    buf.append(block)
                    last_voice = time.time()
                    begun = time.time()
                continue

            buf.append(block)
            if rms > threshold * 0.55:
                last_voice = time.time()
            elif time.time() - last_voice > tail:
                break

            if time.time() - begun > max_sec:
                break

        if not buf or not started:
            return None
        audio = np.concatenate(buf).astype("float32")
        if len(audio) < self.samplerate * 0.35:
            return None
        return audio

    def record_fixed(self, seconds: float):
        """Запись фиксированной длительности (для обучения голоса)."""
        self.clear()
        need = int(seconds / 0.05)
        chunks = []
        for _ in range(need):
            if self._stop.is_set():
                break
            try:
                chunks.append(self.q.get(timeout=0.3))
            except queue.Empty:
                continue
        if not chunks:
            return None
        return np.concatenate(chunks).astype("float32")


def list_devices():
    result = []
    for i, dev in enumerate(sd.query_devices()):
        if dev["max_input_channels"] > 0:
            result.append(f"{i}: {dev['name']} (ins {dev['max_input_channels']})")
    return "\n".join(result)
