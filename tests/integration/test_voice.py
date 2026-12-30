"""Integration tests for the voice process, using the real worker with stand-in libraries."""

import json
import os
import signal
import subprocess
import sys
import threading
import time
from collections.abc import Callable, Iterator
from http.client import HTTPConnection
from pathlib import Path

import pytest

from coach.adapters.voice import IDLE_SECONDS, QwenSpeaker, VoiceUnavailableError, is_installed
from coach.domain.errors import ValidationError
from coach.ports import VoiceState
from coach.room import HOST, TOKEN_HEADER

VOICE_DIR = Path(__file__).parents[2] / "voice"

# Stand-ins for the Apple Silicon libraries. The text of a request picks the behaviour.
STUBS = {
    "huggingface_hub.py": "def snapshot_download(*args, **kwargs):\n    return 'model'\n",
    "mlx/__init__.py": "",
    "mlx/core.py": (
        "def get_active_memory():\n    return 3.4e9\n"
        "def get_cache_memory():\n    return 0\n"
        "def clear_cache():\n    pass\n"
    ),
    "mlx_audio/__init__.py": "",
    "mlx_audio/tts/__init__.py": "",
    "mlx_audio/tts/utils.py": """
import os, time
from array import array

class _Result:
    def __init__(self, samples):
        self.audio = array("d", samples)

class _Model:
    def generate(self, text, **kwargs):
        if text == "crash":
            os._exit(3)
        if text == "broken":
            raise RuntimeError("bad text")
        for _ in range(10000 if text == "endless" else 2):
            if text in ("endless", "slow"):
                time.sleep(0.01 if text == "endless" else 30)
            yield _Result([0.0, 2.0])

def load_model(path):
    time.sleep(float(os.environ.get("FAKE_LOAD_SECONDS", "0")))
    return _Model()
""",
}


class _Clock:
    now = 0.0

    def __call__(self) -> float:
        return self.now


@pytest.fixture
def stubs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    folder = tmp_path / "stubs"
    for name, source in STUBS.items():
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(source, encoding="utf-8")
    monkeypatch.setenv("PYTHONPATH", str(folder))
    return folder


@pytest.fixture
def clock() -> _Clock:
    return _Clock()


def _speaker(home: Path, clock: Callable[[], float], **options: float) -> QwenSpeaker:
    return QwenSpeaker(
        home,
        command=(sys.executable, str(VOICE_DIR / "worker.py")),
        installed=lambda: True,
        clock=clock,
        **options,
    )


@pytest.fixture
def speaker(tmp_path: Path, stubs: Path, clock: _Clock) -> Iterator[QwenSpeaker]:
    voice = _speaker(tmp_path, clock)
    yield voice
    voice.close()


def _wait_for(voice: QwenSpeaker, state: VoiceState) -> None:
    deadline = time.monotonic() + 10
    while voice.status().state != state:
        assert time.monotonic() < deadline, voice.status()
        time.sleep(0.01)


def _ready(voice: QwenSpeaker) -> int:
    voice.set_enabled(True)
    voice.wake()
    _wait_for(voice, VoiceState.READY)
    assert voice._worker is not None
    return voice._worker.process.pid


def _say(voice: QwenSpeaker, text: str) -> list[bytes]:
    return list(voice.speak(text, "Aiden", "natural", "normal"))


def _assert_gone(pid: int) -> None:
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return
        time.sleep(0.02)
    pytest.fail(f"process {pid} is still running")


def test_voice_is_off_until_switched_on_and_the_choice_is_kept(
    speaker: QwenSpeaker, tmp_path: Path, clock: _Clock
) -> None:
    assert speaker.status().state == VoiceState.OFF
    speaker.wake()
    assert speaker._worker is None
    speaker.set_enabled(True)
    assert speaker.status().state == VoiceState.SLEEPING
    assert _speaker(tmp_path, clock).status().enabled
    speaker.set_enabled(False)
    assert not _speaker(tmp_path, clock).status().enabled


def test_speech_is_streamed_as_clipped_16_bit_audio(speaker: QwenSpeaker) -> None:
    _ready(speaker)
    assert speaker.status().memory_gb == 3.4
    assert _say(speaker, "hello") == [b"\0\0\xff\x7f"] * 2
    with pytest.raises(VoiceUnavailableError, match="bad text"):
        _say(speaker, "broken")
    assert _say(speaker, "again")


@pytest.mark.parametrize(
    ("text", "name", "style", "pace"),
    [
        ("hi", "Nobody", "natural", "normal"),
        ("hi", "Aiden", "shouting", "normal"),
        ("hi", "Aiden", "natural", "warp"),
        ("", "Aiden", "natural", "normal"),
        ("x" * 2001, "Aiden", "natural", "normal"),
    ],
)
def test_only_listed_voices_and_sizes_are_spoken(
    speaker: QwenSpeaker, text: str, name: str, style: str, pace: str
) -> None:
    with pytest.raises(ValidationError):
        speaker.speak(text, name, style, pace)


def test_switching_off_frees_the_process_while_loading_speaking_or_idle(
    speaker: QwenSpeaker, monkeypatch: pytest.MonkeyPatch
) -> None:
    pid = _ready(speaker)
    speaker.set_enabled(False)
    _assert_gone(pid)

    pid = _ready(speaker)
    pieces = speaker.speak("endless", "Aiden", "natural", "normal")
    next(pieces)
    assert speaker.status().state == VoiceState.SPEAKING
    speaker.set_enabled(False)
    _assert_gone(pid)
    with pytest.raises(VoiceUnavailableError):
        list(pieces)

    monkeypatch.setenv("FAKE_LOAD_SECONDS", "30")
    speaker.set_enabled(True)
    with pytest.raises(VoiceUnavailableError, match="not ready"):
        _say(speaker, "hello")
    assert speaker.status().state == VoiceState.LOADING
    assert speaker._worker is not None
    pid = speaker._worker.process.pid
    speaker.set_enabled(False)
    _assert_gone(pid)


def test_newer_speech_replaces_an_abandoned_one(speaker: QwenSpeaker) -> None:
    _ready(speaker)
    pieces = speaker.speak("endless", "Aiden", "natural", "normal")
    next(pieces)
    pieces.close()
    assert _say(speaker, "next")


def test_idle_voice_sleeps_and_wakes_again(speaker: QwenSpeaker, clock: _Clock) -> None:
    pid = _ready(speaker)
    clock.now = IDLE_SECONDS - 1
    speaker.sleep_if_idle()
    assert speaker.status().state == VoiceState.READY
    clock.now = IDLE_SECONDS
    speaker.sleep_if_idle()
    _assert_gone(pid)
    assert speaker.status().state == VoiceState.SLEEPING
    _ready(speaker)


def test_crash_and_hang_are_reported_and_recovered(tmp_path: Path, stubs: Path) -> None:
    voice = _speaker(tmp_path, time.monotonic, chunk_timeout=0.5)
    try:
        _ready(voice)
        with pytest.raises(VoiceUnavailableError, match="stopped"):
            _say(voice, "crash")
        _wait_for(voice, VoiceState.FAILED)
        voice.wake()
        _wait_for(voice, VoiceState.READY)
        with pytest.raises(VoiceUnavailableError, match="stopped responding"):
            _say(voice, "slow")
        assert voice.status().state == VoiceState.FAILED
    finally:
        voice.close()


def test_load_that_never_finishes_is_given_up(
    speaker: QwenSpeaker, clock: _Clock, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FAKE_LOAD_SECONDS", "30")
    speaker.set_enabled(True)
    speaker.wake()
    clock.now = 181
    speaker.sleep_if_idle()
    assert speaker.status().reason == "The voice took too long to load."


def test_installed_needs_both_the_environment_and_the_model(tmp_path: Path) -> None:
    folder, cache = tmp_path / "voice", tmp_path / "hub"
    environ = {"HF_HUB_CACHE": str(cache)}
    assert not is_installed(folder, environ)
    python = folder / ".venv" / "bin" / "python"
    python.parent.mkdir(parents=True)
    python.touch()
    (folder / "model.json").write_text('{"id": "a/b", "revision": "r1"}', encoding="utf-8")
    assert not is_installed(folder, environ)
    weights = cache / "models--a--b" / "snapshots" / "r1" / "model.safetensors"
    weights.parent.mkdir(parents=True)
    weights.touch()
    assert is_installed(folder, environ)


def _room_home(tmp_path: Path) -> dict[str, str]:
    """A project folder where the voice looks installed, with a fake `agy`."""
    voice = tmp_path / "voice"
    python = voice / ".venv" / "bin" / "python"
    python.parent.mkdir(parents=True)
    python.write_text(f'#!/bin/sh\nexec "{sys.executable}" "$@"\n', encoding="utf-8")
    python.chmod(0o755)
    (voice / "worker.py").symlink_to(VOICE_DIR / "worker.py")
    (voice / "model.json").write_text('{"id": "a/b", "revision": "r1"}', encoding="utf-8")
    weights = tmp_path / "hub" / "models--a--b" / "snapshots" / "r1" / "model.safetensors"
    weights.parent.mkdir(parents=True)
    weights.touch()
    agy = tmp_path / "agy"
    agy.write_text("#!/bin/sh\nexec sleep 60\n", encoding="utf-8")
    agy.chmod(0o755)
    (tmp_path / "room").mkdir()
    (tmp_path / "room" / "index.html").write_text("__ROOM_TOKEN__", encoding="utf-8")
    return {
        **os.environ,
        "COACH_HOME": str(tmp_path),
        "PATH": f"{tmp_path}{os.pathsep}{os.environ['PATH']}",
        "HF_HUB_CACHE": str(tmp_path / "hub"),
    }


def _children(pid: int) -> list[int]:
    found = subprocess.run(
        ["/usr/bin/pgrep", "-P", str(pid), "-f", "worker.py"], capture_output=True, check=False
    )
    return [int(line) for line in found.stdout.split()]


@pytest.mark.parametrize(
    ("closing", "load_seconds"),
    [
        (signal.SIGINT, "0"),
        (signal.SIGHUP, "0"),
        (signal.SIGTERM, "30"),
        (signal.SIGKILL, "0"),
        (signal.SIGKILL, "30"),
    ],
)
def test_no_voice_process_survives_the_room(
    tmp_path: Path, stubs: Path, closing: signal.Signals, load_seconds: str
) -> None:
    environ = {**_room_home(tmp_path), "FAKE_LOAD_SECONDS": load_seconds}
    with subprocess.Popen(
        [sys.executable, "-m", "coach.cli", "room", "--no-open", "--port", "0"],
        env=environ,
        stdout=subprocess.PIPE,
        text=True,
    ) as process:
        try:
            assert process.stdout is not None
            port = int(process.stdout.readline().rstrip().rstrip("/").rsplit(":", 1)[1])
            connection = HTTPConnection(HOST, port, timeout=5)
            connection.request("GET", "/")
            headers = {TOKEN_HEADER: connection.getresponse().read().decode()}
            assert _children(process.pid) == []
            for path, body in (("/api/voice", {"enabled": True}), ("/api/voice/wake", {})):
                connection = HTTPConnection(HOST, port, timeout=5)
                connection.request("POST", path, json.dumps(body), headers)
                assert connection.getresponse().status == 200
            (worker,) = _children(process.pid)
            threading.Event().wait(0.5)
            process.send_signal(closing)
            process.wait(timeout=10)
        finally:
            process.kill()
    _assert_gone(worker)
