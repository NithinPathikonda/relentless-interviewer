"""Integration tests for the agy conversation and the local interview room server."""

import json
import os
import shutil
import signal
import subprocess
import sys
import threading
from collections.abc import Generator, Iterator
from http.client import HTTPConnection
from pathlib import Path

import pytest

from coach import cli
from coach.adapters.agy import AgyAccount, AgyInterviewer
from coach.adapters.repos import GitRepoLibrary
from coach.domain.errors import AgentError, ValidationError
from coach.ports import ModelOption, Reply, UsageLimit, VoiceState, VoiceStatus
from coach.room import HOST, MAX_BODY_BYTES, TOKEN_HEADER, RoomServer

GIT = shutil.which("git") or "git"
ROOM_DIR = Path(__file__).parents[2] / "room"

FAKE_AGY = """
import json, sys, time
print(json.dumps({"event": "init"}), flush=True)
resumed = sys.argv[sys.argv.index("--conversation") + 1] if "--conversation" in sys.argv else "none"
earlier = 0 if resumed == "none" else 200
for count, line in enumerate(sys.stdin, start=1):
    text = json.loads(line)["message"]["content"]
    if text == "crash":
        print("quota reached", flush=True)
        sys.exit(1)
    if text == "hang":
        time.sleep(60)
    failed = text == "fail"
    print(json.dumps({"event": "result", "result": {
        "conversation_id": "c1",
        "status": "ERROR" if failed else "SUCCESS",
        "error": "model busy",
        "usage": {"total_tokens": earlier + count * 100},
        "response": "" if text == "silent" else f"{text}|turn {count}|resumed {resumed}\\n",
    }}), flush=True)
"""


@pytest.fixture
def agy(tmp_path: Path) -> Iterator[AgyInterviewer]:
    script = tmp_path / "fake_agy.py"
    script.write_text(FAKE_AGY, encoding="utf-8")
    interviewer = AgyInterviewer(
        tmp_path, command=(sys.executable, "-I", str(script)), turn_timeout=5
    )
    yield interviewer
    interviewer.close()


def test_conversation_continues_and_resumes_after_a_crash(agy: AgyInterviewer) -> None:
    agy.start()
    assert agy.ask("h\u00e9llo").text == "h\u00e9llo|turn 1|resumed none"
    assert agy.ask("again").text == "again|turn 2|resumed none"
    with pytest.raises(AgentError, match="quota reached"):
        agy.ask("crash")
    assert agy.ask("back").text == "back|turn 1|resumed c1"
    agy.reset()
    assert agy.ask("new").text == "new|turn 1|resumed none"


def test_failed_and_empty_replies_raise(agy: AgyInterviewer) -> None:
    with pytest.raises(AgentError, match="model busy"):
        agy.ask("fail")
    with pytest.raises(AgentError, match="empty reply"):
        agy.ask("silent")


def test_silent_process_is_stopped_at_the_time_limit(tmp_path: Path) -> None:
    script = tmp_path / "fake_agy.py"
    script.write_text(FAKE_AGY, encoding="utf-8")
    interviewer = AgyInterviewer(
        tmp_path, command=(sys.executable, "-I", str(script)), turn_timeout=0.5
    )
    with pytest.raises(AgentError, match="stopped before answering"):
        interviewer.ask("hang")
    interviewer.close()


def test_second_message_is_refused_while_answering(agy: AgyInterviewer) -> None:
    def ask_and_be_stopped() -> None:
        with pytest.raises(AgentError):
            agy.ask("hang")

    worker = threading.Thread(target=ask_and_be_stopped)
    worker.start()
    try:
        for _ in range(200):
            if agy._turn.locked():
                break
            threading.Event().wait(0.01)
        with pytest.raises(AgentError, match="still answering"):
            agy.ask("too soon")
    finally:
        agy.close()
        worker.join(timeout=5)


def test_missing_agy_is_a_clear_error(tmp_path: Path) -> None:
    with pytest.raises(AgentError, match="Could not start"):
        AgyInterviewer(tmp_path, command=("no-such-agy",)).start()


class _FakeInterviewer:
    def __init__(self) -> None:
        self.asked: list[str] = []
        self.resets = 0
        self.current_model = "m-low"

    @property
    def model(self) -> str:
        return self.current_model

    def use_model(self, model: str) -> None:
        if not model:
            raise AgentError("Choose a model from the list.")
        self.current_model = model

    def ask(self, text: str) -> Reply:
        self.asked.append(text)
        if text == "fail":
            raise AgentError("model busy")
        return Reply(text=f"You said {text}", total_tokens=42)

    def reset(self) -> None:
        self.resets += 1


class _FakeAccount:
    def models(self) -> tuple[ModelOption, ...]:
        return (ModelOption(id="m-low", label="M (Low)"),)

    def limits(self) -> tuple[UsageLimit, ...]:
        raise AgentError("Antigravity did not report your limits.")


class _FakeSpeaker:
    def __init__(self) -> None:
        self.enabled = False
        self.calls: list[str] = []

    def status(self) -> VoiceStatus:
        state = VoiceState.READY if self.enabled else VoiceState.OFF
        return VoiceStatus(self.enabled, state, 3.4 if self.enabled else None)

    def set_enabled(self, enabled: bool) -> None:
        self.enabled = enabled

    def wake(self) -> None:
        self.calls.append("wake")

    def sleep(self) -> None:
        self.calls.append("sleep")

    def speak(self, text: str, speaker: str, style: str, pace: str) -> Generator[bytes]:
        if speaker != "Aiden":
            raise ValidationError("voice", "is not one of the voices")
        if not self.enabled:
            raise AgentError("The human voice is not ready yet.")
        return self._pieces(text)

    def _pieces(self, text: str) -> Generator[bytes]:
        yield b"ab"
        if text == "break":
            raise AgentError("The human voice stopped.")
        yield b"cd"

    def close(self) -> None:
        self.calls.append("close")


@pytest.fixture
def room(tmp_path: Path) -> Iterator[tuple[RoomServer, _FakeInterviewer]]:
    interviewer = _FakeInterviewer()
    with RoomServer(
        ROOM_DIR,
        interviewer,
        GitRepoLibrary(tmp_path / "repos"),
        _FakeAccount(),
        _FakeSpeaker(),
        port=0,
    ) as server:
        thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01})
        thread.start()
        yield server, interviewer
        server.shutdown()
        thread.join()


def _call(
    server: RoomServer,
    method: str,
    path: str,
    body: str | None = None,
    headers: dict[str, str] | None = None,
) -> tuple[int, str, str]:
    connection = HTTPConnection(HOST, server.server_port, timeout=5)
    try:
        connection.request(method, path, body, headers or {})
        response = connection.getresponse()
        policy = response.getheader("Content-Security-Policy", "")
        return response.status, response.read().decode(), policy
    finally:
        connection.close()


def test_page_is_served_with_its_token_and_nothing_else_is_readable(
    room: tuple[RoomServer, _FakeInterviewer],
) -> None:
    server, _ = room
    status, page, policy = _call(server, "GET", "/")
    assert status == 200
    assert server.token in page
    assert "script-src 'self'" in policy
    assert _call(server, "GET", "/room.js")[0] == 200
    assert _call(server, "GET", "/room.css")[0] == 200
    assert _call(server, "GET", "/icon.svg")[0] == 200
    assert "img-src 'self'" in policy
    assert _call(server, "GET", "/../pyproject.toml")[0] == 404
    assert _call(server, "GET", "/", headers={"Host": "evil.example"})[0] == 404


def test_messages_reach_the_interviewer(room: tuple[RoomServer, _FakeInterviewer]) -> None:
    server, interviewer = room
    headers = {TOKEN_HEADER: server.token, "Origin": server.url.rstrip("/")}
    status, body, _ = _call(server, "POST", "/api/message", '{"text": " hi "}', headers)
    assert (status, json.loads(body)) == (200, {"reply": "You said hi", "total_tokens": 42})
    status, body, _ = _call(server, "POST", "/api/message", '{"text": "fail"}', headers)
    assert (status, json.loads(body)) == (502, {"error": "model busy"})
    assert _call(server, "POST", "/api/reset", "{}", headers)[0] == 200
    assert interviewer.resets == 1
    for bad in ("", "{", "[]", '{"text": 1}', '{"text": "  "}', "x" * (MAX_BODY_BYTES + 1)):
        assert _call(server, "POST", "/api/message", bad, headers)[0] == 400
    assert _call(server, "POST", "/other", "{}", headers)[0] == 404
    assert interviewer.asked == ["hi", "fail"]


@pytest.mark.parametrize(
    "changes",
    [{TOKEN_HEADER: "wrong"}, {"Origin": "https://evil.example"}, {"Host": "evil.example"}],
)
def test_other_websites_cannot_send_commands(
    room: tuple[RoomServer, _FakeInterviewer], changes: dict[str, str]
) -> None:
    server, interviewer = room
    headers = {TOKEN_HEADER: server.token, **changes}
    assert _call(server, "POST", "/api/message", '{"text": "hi"}', headers)[0] == 403
    assert _call(server, "POST", "/api/reset", "{}", headers)[0] == 403
    assert interviewer.asked == []
    assert interviewer.resets == 0


def test_room_command_reports_a_busy_or_invalid_port(
    room: tuple[RoomServer, _FakeInterviewer],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    server, _ = room
    monkeypatch.setenv("COACH_HOME", str(ROOM_DIR.parent))
    args = ["room", "--no-open", "--port"]
    assert cli.main([*args, str(server.server_port)]) == cli.EXIT_AGENT
    assert "already be running" in capsys.readouterr().err
    assert cli.main([*args, "70000"]) == cli.EXIT_VALIDATION


def _git_repo(folder: Path, content: str = "first") -> Path:
    folder.mkdir(exist_ok=True)
    (folder / "app.py").write_text(content, encoding="utf-8")
    identity = ("-c", "user.name=Test", "-c", "user.email=test@example.com")
    for command in (("init", "-q"), ("add", "."), (*identity, "commit", "-q", "-m", content)):
        subprocess.run([GIT, "-C", str(folder), *command], check=True)
    return folder


def test_repository_copy_is_refreshed_and_original_untouched(tmp_path: Path) -> None:
    original = _git_repo(tmp_path / "My App")
    library = GitRepoLibrary(tmp_path / "repos")
    copy = library.fetch(str(original))
    assert copy == tmp_path / "repos" / "My-App"
    (copy / "app.py").write_text("changed in the copy", encoding="utf-8")
    assert (original / "app.py").read_text(encoding="utf-8") == "first"

    _git_repo(original, "second")
    assert (library.fetch(str(original)) / "app.py").read_text(encoding="utf-8") == "second"
    assert [item.name for item in (tmp_path / "repos").iterdir()] == ["My-App"]


@pytest.mark.parametrize(
    "source",
    ["", "relative", "/no/such/folder", "http://example.com/a/b", "--upload-pack=x", "https://x"],
)
def test_unusable_repository_sources_are_rejected(tmp_path: Path, source: str) -> None:
    with pytest.raises(ValidationError):
        GitRepoLibrary(tmp_path / "repos").fetch(source)


def test_plain_and_empty_folders_give_a_reason_and_keep_the_last_copy(tmp_path: Path) -> None:
    library = GitRepoLibrary(tmp_path / "repos")
    plain = tmp_path / "plain"
    plain.mkdir()
    with pytest.raises(ValidationError, match="not a Git repository"):
        library.fetch(str(plain))

    copy = library.fetch(str(_git_repo(tmp_path / "app")))
    (tmp_path / "app" / ".git" / "HEAD").write_text("broken", encoding="utf-8")
    with pytest.raises(ValidationError, match="could not be copied"):
        library.fetch(str(tmp_path / "app"))
    assert (copy / "app.py").exists()


def test_room_copies_a_repository(
    room: tuple[RoomServer, _FakeInterviewer], tmp_path: Path
) -> None:
    server, _ = room
    headers = {TOKEN_HEADER: server.token}
    body = json.dumps({"text": str(_git_repo(tmp_path / "app"))})
    status, reply, _ = _call(server, "POST", "/api/repo", body, headers)
    assert (status, json.loads(reply)) == (200, {"name": "app"})
    status, reply, _ = _call(server, "POST", "/api/repo", '{"text": "nope"}', headers)
    assert status == 400
    assert "full path" in json.loads(reply)["error"]
    assert _call(server, "POST", "/api/repo", "{}", headers)[0] == 400
    assert _call(server, "POST", "/api/repo", body)[0] == 403


@pytest.mark.parametrize("closing", [signal.SIGINT, signal.SIGTERM, signal.SIGHUP])
def test_closing_the_room_also_stops_agy(tmp_path: Path, closing: signal.Signals) -> None:
    pid_file = tmp_path / "agy.pid"
    fake = tmp_path / "agy"
    fake.write_text(f'#!/bin/sh\necho $$ > "{pid_file}"\nexec sleep 60\n', encoding="utf-8")
    fake.chmod(0o755)
    path = f"{tmp_path}{os.pathsep}{os.environ['PATH']}"
    with subprocess.Popen(
        [sys.executable, "-m", "coach.cli", "room", "--no-open", "--port", "0"],
        env={**os.environ, "COACH_HOME": str(tmp_path), "PATH": path},
        stdout=subprocess.PIPE,
        text=True,
    ) as process:
        assert process.stdout is not None
        assert "Interview room" in process.stdout.readline()
        for _ in range(500):
            if pid_file.exists() and pid_file.read_text(encoding="utf-8").strip():
                break
            threading.Event().wait(0.01)
        process.send_signal(closing)
        try:
            assert process.wait(timeout=5) == 0
        finally:
            process.kill()
    with pytest.raises(ProcessLookupError):
        os.kill(int(pid_file.read_text(encoding="utf-8")), 0)


def test_changing_model_keeps_the_conversation_and_token_total(agy: AgyInterviewer) -> None:
    assert agy.ask("one").total_tokens == 100
    assert agy.ask("two").total_tokens == 200
    agy.use_model("other-model")
    assert agy.model == "other-model"
    reply = agy.ask("three")
    assert reply == Reply(text="three|turn 1|resumed c1", total_tokens=300)
    agy.reset()
    assert agy.ask("four").total_tokens == 100
    with pytest.raises(AgentError, match="Choose a model"):
        agy.use_model("--dangerously-skip-permissions")


def test_account_reads_models_and_limits(tmp_path: Path) -> None:
    script = tmp_path / "fake_agy.py"
    script.write_text(
        """
import json, sys
if sys.argv[1] == "models":
    print("Fetching available models...\\nm-low\\tM (Low)\\n")
else:
    print(json.dumps({"command": {"data": {"groups": [{"description": "Models: M", "buckets": [
        {"window": "5h", "remaining_fraction": 0.869, "reset_time": "2026-01-01T00:00:00Z"},
        {"window": "weekly", "remaining_fraction": 1},
    ]}]}}}))
""",
        encoding="utf-8",
    )
    account = AgyAccount(tmp_path, command=(sys.executable, "-I", str(script)))
    assert account.models() == (ModelOption(id="m-low", label="M (Low)"),)
    assert account.limits() == (
        UsageLimit(
            models="Models: M", window="5h", remaining_percent=86, resets_at="2026-01-01T00:00:00Z"
        ),
        UsageLimit(models="Models: M", window="weekly", remaining_percent=100, resets_at=None),
    )
    script.write_text("print('{}')", encoding="utf-8")
    with pytest.raises(AgentError, match="did not report"):
        account.limits()
    with pytest.raises(AgentError, match="Could not read"):
        AgyAccount(tmp_path, command=("no-such-agy",)).models()


def test_room_reports_models_and_changes_them(room: tuple[RoomServer, _FakeInterviewer]) -> None:
    server, interviewer = room
    headers = {TOKEN_HEADER: server.token}
    status, body, _ = _call(server, "GET", "/api/models", headers=headers)
    assert status == 200
    assert json.loads(body) == {
        "models": [{"id": "m-low", "label": "M (Low)"}],
        "selected": "m-low",
    }
    assert _call(server, "GET", "/api/limits", headers=headers)[0] == 502
    assert _call(server, "GET", "/api/models")[0] == 403
    assert _call(server, "POST", "/api/model", '{"text": "m-high"}', headers)[0] == 200
    assert interviewer.model == "m-high"
    assert _call(server, "POST", "/api/model", "{}", headers)[0] == 502


def test_room_switches_the_voice_and_streams_speech(
    room: tuple[RoomServer, _FakeInterviewer],
) -> None:
    server, _ = room
    headers = {TOKEN_HEADER: server.token}
    speech = {"text": "hi", "voice": "Aiden", "style": "natural", "pace": "normal"}

    status, body, _ = _call(server, "GET", "/api/voice", headers=headers)
    assert (status, json.loads(body)["state"]) == (200, "off")
    assert _call(server, "POST", "/api/speech", json.dumps(speech), headers)[0] == 503
    status, body, _ = _call(server, "POST", "/api/voice", '{"enabled": true}', headers)
    assert json.loads(body) == {
        "enabled": True,
        "state": "ready",
        "memory_gb": 3.4,
        "reason": None,
    }
    for path in ("/api/voice/wake", "/api/voice/sleep"):
        assert _call(server, "POST", path, "{}", headers)[0] == 200
    for bad in ('{"enabled": "yes"}', "[]", "{"):
        assert _call(server, "POST", "/api/voice", bad, headers)[0] == 400

    # Each piece is length-prefixed; the empty piece says the speech is complete.
    status, audio, _ = _call(server, "POST", "/api/speech", json.dumps(speech), headers)
    assert (status, audio) == (200, "\0\0\0\2ab\0\0\0\2cd\0\0\0\0")
    broken = json.dumps({**speech, "text": "break"})
    assert _call(server, "POST", "/api/speech", broken, headers)[1] == "\0\0\0\2ab"
    wrong = json.dumps({**speech, "voice": "Nobody"})
    assert _call(server, "POST", "/api/speech", wrong, headers)[0] == 400


def test_other_websites_cannot_use_the_voice(
    room: tuple[RoomServer, _FakeInterviewer],
) -> None:
    server, _ = room
    for headers in ({}, {TOKEN_HEADER: server.token, "Origin": "https://evil.example"}):
        assert _call(server, "GET", "/api/voice", headers=headers)[0] == 403
        assert _call(server, "POST", "/api/voice", '{"enabled": true}', headers)[0] == 403
        assert _call(server, "POST", "/api/speech", "{}", headers)[0] == 403
