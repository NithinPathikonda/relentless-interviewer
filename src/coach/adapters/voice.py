"""Runs the local Qwen voice as a child process that exists only while it is wanted."""

import base64
import json
import os
import queue
import signal
import subprocess
import time
from collections.abc import Callable, Generator, Mapping, Sequence
from contextlib import suppress
from dataclasses import dataclass, field
from pathlib import Path
from threading import Event, Lock, RLock, Thread

from coach.domain.errors import AgentError, ValidationError
from coach.ports import VoiceState, VoiceStatus

SPEAKERS = ("Aiden", "Ryan")
_NATURAL = (
    "Speak like an experienced interviewer talking to one person: relaxed, natural rhythm, "
    "small pauses, and stress the key word of the question. Not an announcer."
)
STYLES = {
    "natural": _NATURAL,
    "friendly": (
        "Speak warmly and casually, like a helpful colleague, lightly smiling, with a flowing "
        "rhythm and small pauses. Stress the key word. Not an announcer."
    ),
    "strict": (
        "Speak like a demanding senior interviewer: calm, direct and serious, with clear "
        "pauses and firm stress on the key word. Not an announcer."
    ),
}
# Changing the pace in the instruction keeps the pitch natural.
PACES = {
    "slower": " Speak very slowly, taking your time.",
    "normal": "",
    "faster": " Speak very fast, at a brisk pace.",
}
MAX_SPEECH_CHARS = 2000
IDLE_SECONDS = 600.0
LOAD_TIMEOUT_SECONDS = 180.0
CHUNK_TIMEOUT_SECONDS = 30.0
STOP_TIMEOUT_SECONDS = 3.0
_MONITOR_SECONDS = 1.0


class VoiceUnavailableError(AgentError):
    """Raised when the local voice cannot speak right now."""


@dataclass
class _Worker:
    """One running worker process and what it has told us."""

    process: subprocess.Popen[str]
    started: float
    ready: Event = field(default_factory=Event)
    events: queue.Queue[dict[str, object]] = field(default_factory=queue.Queue)
    memory_gb: float | None = None


class QwenSpeaker:
    """Local voice: off by default, loaded on demand, stopped when idle or switched off."""

    def __init__(  # noqa: PLR0913 - the extras are keyword-only test seams
        self,
        home: Path,
        *,
        command: Sequence[str] | None = None,
        installed: Callable[[], bool] | None = None,
        clock: Callable[[], float] = time.monotonic,
        idle_seconds: float = IDLE_SECONDS,
        load_timeout: float = LOAD_TIMEOUT_SECONDS,
        chunk_timeout: float = CHUNK_TIMEOUT_SECONDS,
    ) -> None:
        """Read the saved switch. Nothing is loaded until it is needed."""
        self._home = home
        folder = home / "voice"
        self._command = tuple(
            command or (str(folder / ".venv" / "bin" / "python"), str(folder / "worker.py"))
        )
        self._installed = installed or (lambda: is_installed(folder, os.environ))
        self._clock = clock
        self._idle_seconds = idle_seconds
        self._load_timeout = load_timeout
        self._chunk_timeout = chunk_timeout
        self._settings = home / "data" / "voice.json"
        self._log = home / "data" / "voice.log"
        self._lock = RLock()
        self._turn = Lock()
        self._worker: _Worker | None = None
        self._failure: str | None = None
        self._enabled = self._read_enabled()
        self._last_used = clock()
        self._request_id = 0
        self._speaking = False
        self._closed = Event()
        Thread(target=self._monitor, daemon=True).start()

    def status(self) -> VoiceStatus:
        """Say whether the voice is on and what it is doing."""
        with self._lock:
            self._notice_exit()
            worker = self._worker
            memory = None if worker is None else worker.memory_gb
            return VoiceStatus(self._enabled, self._state(), memory, self._failure)

    def set_enabled(self, enabled: bool) -> None:
        """Switch the voice on or off and remember it. Off frees all its memory."""
        with self._lock:
            self._enabled = enabled
            self._failure = None
            self._settings.parent.mkdir(parents=True, exist_ok=True)
            self._settings.write_text(json.dumps({"enabled": enabled}), encoding="utf-8")
        if not enabled:
            self.sleep()

    def wake(self) -> None:
        """Start loading in the background if the voice is on and installed."""
        with self._lock:
            self._notice_exit()
            self._last_used = self._clock()
            if not self._enabled or self._worker is not None or not self._installed():
                return
            self._failure = None
            self._worker = self._start_worker()

    def sleep(self) -> None:
        """Stop the worker so it uses no memory; the next speech loads it again."""
        with self._lock:
            worker, self._worker = self._worker, None
        if worker is not None:
            _stop(worker.process)

    def sleep_if_idle(self) -> None:
        """Free memory after a long silence, and give up on a load that never finishes."""
        with self._lock:
            self._notice_exit()
            worker = self._worker
            if worker is None or self._speaking:
                return
            now = self._clock()
            if not worker.ready.is_set() and now - worker.started > self._load_timeout:
                self._failure = "The voice took too long to load."
            elif now - self._last_used < self._idle_seconds:
                return
        self.sleep()

    def speak(self, text: str, speaker: str, style: str, pace: str) -> Generator[bytes]:
        """Return speech as pieces of 16-bit mono 24 kHz audio, as it is made."""
        if speaker not in SPEAKERS:
            raise ValidationError("voice", "is not one of the voices")
        if style not in STYLES or pace not in PACES:
            raise ValidationError("style", "is not one of the speaking styles")
        if not text or len(text) > MAX_SPEECH_CHARS:
            raise ValidationError("text", f"must be 1 to {MAX_SPEECH_CHARS} characters")
        with self._lock:
            self.wake()
            worker = self._worker
            if worker is None or not worker.ready.is_set():
                raise VoiceUnavailableError("The human voice is not ready yet.")
            self._request_id += 1
            request_id = self._request_id
            if request_id > 1:
                _send(worker.process, {"cancel": request_id - 1})
        request = {
            "id": request_id,
            "text": text,
            "speaker": speaker,
            "style": STYLES[style] + PACES[pace],
        }
        return self._stream(worker, request)

    def close(self) -> None:
        """Stop the worker for good."""
        self._closed.set()
        self.sleep()

    def _stream(self, worker: _Worker, request: dict[str, object]) -> Generator[bytes]:
        if not self._turn.acquire(timeout=self._chunk_timeout):
            raise VoiceUnavailableError("The human voice is busy.")
        finished = False
        try:
            self._speaking = True
            _send(worker.process, request)
            while True:
                event = self._next_event(worker, request["id"])
                if event.get("event") == "audio":
                    yield base64.b64decode(str(event["pcm"]))
                    continue
                finished = True
                if event.get("event") != "done":
                    raise VoiceUnavailableError(str(event.get("message") or "Speech failed."))
                return
        finally:
            if not finished:
                _send(worker.process, {"cancel": request["id"]})
            self._speaking = False
            self._last_used = self._clock()
            self._turn.release()

    def _next_event(self, worker: _Worker, request_id: object) -> dict[str, object]:
        waited = 0.0
        while waited < self._chunk_timeout:
            if request_id != self._request_id:
                raise VoiceUnavailableError("Replaced by newer speech.")
            try:
                event = worker.events.get(timeout=0.1)
            except queue.Empty:
                if worker.process.poll() is not None:
                    raise VoiceUnavailableError("The human voice stopped.") from None
                waited += 0.1
                continue
            if event.get("id") == request_id:
                return event
        self.sleep()
        self._failure = "The voice stopped responding."
        raise VoiceUnavailableError(self._failure)

    def _state(self) -> VoiceState:
        if not self._installed():
            return VoiceState.NOT_INSTALLED
        if not self._enabled:
            return VoiceState.OFF
        if self._failure is not None:
            return VoiceState.FAILED
        if self._worker is None:
            return VoiceState.SLEEPING
        if not self._worker.ready.is_set():
            return VoiceState.LOADING
        return VoiceState.SPEAKING if self._speaking else VoiceState.READY

    def _start_worker(self) -> _Worker | None:
        self._log.parent.mkdir(parents=True, exist_ok=True)
        try:
            with self._log.open("w", encoding="utf-8") as log:
                process = subprocess.Popen(  # noqa: S603 - fixed command, no shell
                    self._command,
                    cwd=self._home,
                    env={**os.environ, "HF_HUB_OFFLINE": "1"},
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=log,
                    encoding="utf-8",
                    errors="replace",
                    start_new_session=True,
                )
        except OSError as exc:
            self._failure = f"Could not start the voice: {exc.strerror}"
            return None
        worker = _Worker(process, self._clock())
        Thread(target=_read_events, args=(worker,), daemon=True).start()
        return worker

    def _notice_exit(self) -> None:
        worker = self._worker
        if worker is None or worker.process.poll() is None:
            return
        self._worker = None
        _stop(worker.process)
        self._failure = "The voice stopped unexpectedly. Details are in data/voice.log."

    def _monitor(self) -> None:
        while not self._closed.wait(_MONITOR_SECONDS):
            self.sleep_if_idle()

    def _read_enabled(self) -> bool:
        try:
            saved: object = json.loads(self._settings.read_text(encoding="utf-8"))
        except OSError, ValueError:
            return False
        return isinstance(saved, dict) and saved.get("enabled") is True


def is_installed(folder: Path, environ: Mapping[str, str]) -> bool:
    """Whether the voice environment and the pinned model are both on this computer."""
    try:
        model: object = json.loads((folder / "model.json").read_text(encoding="utf-8"))
    except OSError, ValueError:
        return False
    if not isinstance(model, dict):
        return False
    home = environ.get("HF_HOME") or str(Path.home() / ".cache" / "huggingface")
    cache = Path(environ.get("HF_HUB_CACHE") or Path(home) / "hub")
    name = "models--" + str(model.get("id")).replace("/", "--")
    weights = cache / name / "snapshots" / str(model.get("revision")) / "model.safetensors"
    return (folder / ".venv" / "bin" / "python").exists() and weights.exists()


def _read_events(worker: _Worker) -> None:
    if worker.process.stdout is None:
        return
    for line in worker.process.stdout:
        try:
            event: object = json.loads(line)
        except ValueError:
            continue
        if not isinstance(event, dict):
            continue
        memory = event.get("memory_gb")
        if isinstance(memory, int | float):
            worker.memory_gb = float(memory)
        if event.get("event") == "ready":
            worker.ready.set()
        else:
            worker.events.put(event)


def _send(process: subprocess.Popen[str], message: dict[str, object]) -> None:
    if process.stdin is None:
        return
    with suppress(OSError, ValueError):
        process.stdin.write(json.dumps(message) + "\n")
        process.stdin.flush()


def _stop(process: subprocess.Popen[str]) -> None:
    """Ask the worker to leave, then kill it and anything it started."""
    if process.stdin is not None:
        with suppress(OSError):
            process.stdin.close()
    with suppress(subprocess.TimeoutExpired):
        process.wait(timeout=STOP_TIMEOUT_SECONDS)
    with suppress(ProcessLookupError, PermissionError):
        os.killpg(process.pid, signal.SIGKILL)
    process.wait()
