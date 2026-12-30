"""Browser-only live Speech-to-Text (YouTube / web videos) using PipeWire/PulseAudio + faster-whisper."""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
import threading
import time
from typing import Callable

from PySide6.QtCore import QObject, Signal

from .lyrics import LyricLine, Word, estimate_words

BROWSER_TOKENS: tuple[str, ...] = (
    "chrome",
    "chromium",
    "firefox",
    "brave",
    "edge",
    "msedge",
    "opera",
    "vivaldi",
    "zen",
    "librewolf",
    "floorp",
    "waterfox",
    "arc",
    "thorium",
    "plasma-browser-integration",
    "browser",
)

# Common Whisper silence hallucinations to ignore
_HALLUCINATIONS: set[str] = {
    "thank you",
    "thank you.",
    "thanks for watching",
    "thanks for watching.",
    "gracias",
    "gracias.",
    "subtitulos realizados por la comunidad de amara.org",
    "suscribete",
    "suscríbete",
    "you",
    "...",
    ".",
}


def is_browser_track(track) -> bool:
    """Strictly True ONLY when the active media session belongs to a web browser."""
    if track is None:
        return False
    haystack = f"{getattr(track, 'source', '')} {getattr(track, 'bus_name', '') or ''}".lower()
    return any(tok in haystack for tok in BROWSER_TOKENS)


def _find_browser_sink_input() -> str | None:
    """Returns the PipeWire/PulseAudio Sink Input index of an active browser audio stream."""
    if not shutil.which("pactl"):
        return None
    try:
        out = subprocess.check_output(
            ["pactl", "list", "sink-inputs"],
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=2.0,
        )
    except Exception:
        return None

    blocks = re.split(r"(?=Sink Input #\d+)", out)
    fallback_idx: str | None = None
    for block in blocks:
        m = re.match(r"Sink Input #(\d+)", block.strip())
        if not m:
            continue
        idx = m.group(1)
        low = block.lower()
        if any(tok in low for tok in BROWSER_TOKENS):
            # Prefer uncorked (actively playing) browser stream
            if "corked: no" in low:
                return idx
            if fallback_idx is None:
                fallback_idx = idx
    return fallback_idx


def _default_monitor_source() -> str | None:
    if not shutil.which("pactl"):
        return None
    try:
        sink = subprocess.check_output(
            ["pactl", "get-default-sink"],
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=1.5,
        ).strip()
        if sink:
            return f"{sink}.monitor"
    except Exception:
        pass
    return None


class BrowserSTT(QObject):
    """Captures browser audio and transcribes speech in real time into timed LyricLines."""

    lineTranscribed = Signal(object)  # LyricLine
    statusChanged = Signal(str)

    SAMPLE_RATE = 16000
    CHUNK_SECONDS = 2.6

    def __init__(self) -> None:
        super().__init__()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._proc: subprocess.Popen | None = None
        self._model = None
        self._model_size = "tiny"
        self._lock = threading.Lock()

    @property
    def is_running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def start(self, get_time: Callable[[], float], model_size: str = "tiny") -> None:
        self.stop()
        self._stop.clear()
        self._model_size = model_size
        self._thread = threading.Thread(
            target=self._run,
            args=(get_time,),
            daemon=True,
            name="ode-browser-stt",
        )
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        with self._lock:
            if self._proc is not None:
                try:
                    self._proc.terminate()
                    self._proc.wait(timeout=1.0)
                except Exception:
                    try:
                        self._proc.kill()
                    except Exception:
                        pass
                self._proc = None
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=1.5)
        self._thread = None

    def _emit_status(self, text: str) -> None:
        try:
            self.statusChanged.emit(text)
        except RuntimeError:
            pass

    def _emit_line(self, line: LyricLine) -> None:
        try:
            self.lineTranscribed.emit(line)
        except RuntimeError:
            pass

    def _load_model(self):
        if self._model is not None:
            return self._model
        try:
            from faster_whisper import WhisperModel
        except ImportError:
            self._emit_status("Browser STT unavailable (install faster-whisper)")
            return None

        self._emit_status(f"Browser STT: loading '{self._model_size}' model…")
        try:
            self._model = WhisperModel(self._model_size, device="cpu", compute_type="int8")
            return self._model
        except Exception as exc:
            self._emit_status(f"Browser STT model error: {exc}")
            return None

    def _run(self, get_time: Callable[[], float]) -> None:
        model = self._load_model()
        if model is None or self._stop.is_set():
            return

        if sys.platform.startswith("linux"):
            self._run_linux(model, get_time)
        elif sys.platform == "win32":
            self._run_windows(model, get_time)
        else:
            self._emit_status("Browser STT not supported on this OS")

    def _run_linux(self, model, get_time: Callable[[], float]) -> None:
        import numpy as np

        if not shutil.which("parec"):
            self._emit_status("Browser STT needs parec (pipewire-pulse)")
            return

        mon = _default_monitor_source()
        cmd = [
            "parec",
            "--raw",
            "--format=s16le",
            f"--rate={self.SAMPLE_RATE}",
            "--channels=1",
        ]
        if mon:
            cmd.append(f"--device={mon}")
        self._emit_status("Live Speech-to-Text (Browser · listening…)")

        try:
            proc = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
            )
        except Exception as exc:
            self._emit_status(f"Browser STT capture error: {exc}")
            return

        with self._lock:
            self._proc = proc

        bytes_per_chunk = int(self.SAMPLE_RATE * self.CHUNK_SECONDS * 2)  # int16 = 2 bytes
        try:
            while not self._stop.is_set() and proc.stdout is not None:
                raw = proc.stdout.read(bytes_per_chunk)
                if not raw or len(raw) < self.SAMPLE_RATE:  # < 0.5s
                    if proc.poll() is not None:
                        break
                    continue
                audio = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
                self._transcribe_chunk(model, audio, get_time)
        finally:
            with self._lock:
                if self._proc is proc:
                    self._proc = None
            try:
                proc.terminate()
            except Exception:
                pass

    def _run_windows(self, model, get_time: Callable[[], float]) -> None:
        import numpy as np

        try:
            import soundcard as sc
        except ImportError:
            self._emit_status("Browser STT on Windows needs 'soundcard'")
            return

        self._emit_status("Live Speech-to-Text (Browser)")
        try:
            speaker = sc.default_speaker()
            mic = sc.get_microphone(id=str(speaker.name), include_loopback=True)
            frames = int(self.SAMPLE_RATE * self.CHUNK_SECONDS)
            with mic.recorder(samplerate=self.SAMPLE_RATE, channels=1) as rec:
                while not self._stop.is_set():
                    data = rec.record(numframes=frames)
                    audio = np.asarray(data[:, 0], dtype=np.float32)
                    self._transcribe_chunk(model, audio, get_time)
        except Exception as exc:
            self._emit_status(f"Browser STT capture error: {exc}")

    def _transcribe_chunk(self, model, audio, get_time: Callable[[], float]) -> None:
        import numpy as np

        # Quick RMS energy gate to skip silence and avoid hallucinations
        rms = float(np.sqrt(np.mean(audio * audio))) if audio.size else 0.0
        if rms < 0.0025:
            return

        try:
            segments, _info = model.transcribe(
                audio,
                beam_size=1,
                vad_filter=False,
                no_speech_threshold=0.65,
                word_timestamps=True,
                condition_on_previous_text=False,
            )
            seg_list = list(segments)
        except Exception:
            return

        if self._stop.is_set() or not seg_list:
            return

        now_t = get_time() - 0.05
        text_parts: list[str] = []
        raw_words: list[tuple[str, float, float]] = []
        for seg in seg_list:
            txt = (seg.text or "").strip()
            if not txt:
                continue
            text_parts.append(txt)
            if seg.words:
                for w in seg.words:
                    wt = (w.word or "").strip()
                    if wt:
                        raw_words.append((wt, float(w.start), float(w.end)))

        full_text = " ".join(text_parts).strip()
        if not full_text or full_text.lower() in _HALLUCINATIONS or len(full_text) < 2:
            return

        # Anchor the transcribed phrase cleanly right at now_t so all 18 styles & Island animate it live
        span = max(1.2, min(self.CHUNK_SECONDS, 3.2))
        if raw_words:
            base_s = raw_words[0][1]
            total_s = max(raw_words[-1][2] - base_s, 0.35)
            scale = min(span / total_s, 1.4)
            words = [
                Word(
                    text=wt,
                    start=now_t + (ws - base_s) * scale,
                    end=now_t + max((we - base_s) * scale, (ws - base_s) * scale + 0.08),
                )
                for wt, ws, we in raw_words
            ]
            line = LyricLine(start=words[0].start, end=words[-1].end + 0.6, words=words)
        else:
            words = estimate_words(full_text, now_t, now_t + span)
            if not words:
                return
            line = LyricLine(start=now_t, end=now_t + span + 0.6, words=words)

        self._emit_line(line)
