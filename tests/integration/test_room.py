"""Integration tests for the agy conversation and the local interview room server."""

import json
import os
import shutil
import signal
import subprocess
import sys
import threading
from collections.abc import Iterator
from http.client import HTTPConnection
from pathlib import Path

import pytest

from coach import cli
from coach.adapters.agy import AgyInterviewer
from coach.adapters.repos import GitRepoLibrary
from coach.domain.errors import AgentError, ValidationError
from coach.room import HOST, MAX_BODY_BYTES, TOKEN_HEADER, RoomServer

GIT = shutil.which("git") or "git"
ROOM_DIR = Path(__file__).parents[2] / "room"

FAKE_AGY = """
import json, sys, time
print(json.dumps({"event": "init"}), flush=True)
resumed = sys.argv[sys.argv.index("--conversation") + 1] if "--conversation" in sys.argv else "none"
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
    assert agy.ask("h\u00e9llo") == "h\u00e9llo|turn 1|resumed none"
    assert agy.ask("again") == "again|turn 2|resumed none"
    with pytest.raises(AgentError, match="quota reached"):
        agy.ask("crash")
    assert agy.ask("back") == "back|turn 1|resumed c1"
    agy.reset()
    assert agy.ask("new") == "new|turn 1|resumed none"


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

    def ask(self, text: str) -> str:
        self.asked.append(text)
        if text == "fail":
            raise AgentError("model busy")
        return f"You said {text}"

    def reset(self) -> None:
        self.resets += 1


@pytest.fixture
def room(tmp_path: Path) -> Iterator[tuple[RoomServer, _FakeInterviewer]]:
    interviewer = _FakeInterviewer()
    with RoomServer(ROOM_DIR, interviewer, GitRepoLibrary(tmp_path / "repos"), port=0) as server:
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
    assert _call(server, "GET", "/../pyproject.toml")[0] == 404
    assert _call(server, "GET", "/", headers={"Host": "evil.example"})[0] == 404


def test_messages_reach_the_interviewer(room: tuple[RoomServer, _FakeInterviewer]) -> None:
    server, interviewer = room
    headers = {TOKEN_HEADER: server.token, "Origin": server.url.rstrip("/")}
    status, body, _ = _call(server, "POST", "/api/message", '{"text": " hi "}', headers)
    assert (status, json.loads(body)) == (200, {"reply": "You said hi"})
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
