"""Keeps one Antigravity CLI conversation open and exchanges one message per turn."""

import json
import os
import signal
import subprocess
from collections.abc import Sequence
from contextlib import suppress
from pathlib import Path
from threading import Lock, Timer

from coach.domain.errors import AgentError

DEFAULT_COMMAND = (
    "agy",
    "--input-format",
    "stream-json",
    "--output-format",
    "stream-json",
    "--mode",
    "auto",
    "--sandbox",
    # Higher levels made each spoken reply slower without asking better questions.
    "--effort",
    "low",
)
DEFAULT_TURN_TIMEOUT_SECONDS = 300.0


class AgyInterviewer:
    """Interviewer backed by a long-running `agy` process, resumed if it stops."""

    def __init__(
        self,
        home: Path,
        *,
        command: Sequence[str] = DEFAULT_COMMAND,
        turn_timeout: float = DEFAULT_TURN_TIMEOUT_SECONDS,
    ) -> None:
        """Configure the project folder, command and time limit for one reply."""
        self._home = home
        self._command = tuple(command)
        self._turn_timeout = turn_timeout
        self._turn = Lock()
        self._process: subprocess.Popen[str] | None = None
        self._conversation_id: str | None = None

    def start(self) -> None:
        """Start the process early so the first question does not wait for it."""
        with self._turn:
            self._running_process()

    def ask(self, text: str) -> str:
        """Send one message and return the complete reply."""
        if not self._turn.acquire(blocking=False):
            raise AgentError("The interviewer is still answering. Wait for it to finish.")
        try:
            process = self._running_process()
            self._send(process, text)
            return self._read_reply(process)
        finally:
            self._turn.release()

    def reset(self) -> None:
        """Forget the conversation and get a new one ready; abandon any reply in progress."""
        self._stop()
        with self._turn:
            self._stop()
            self._conversation_id = None
            self._running_process()

    def close(self) -> None:
        """Stop the process."""
        self._stop()

    def _running_process(self) -> subprocess.Popen[str]:
        if self._process is not None and self._process.poll() is None:
            return self._process
        self._stop()
        resume = () if self._conversation_id is None else ("--conversation", self._conversation_id)
        try:
            self._process = subprocess.Popen(  # noqa: S603 - fixed command, no shell, no user input
                [*self._command, *resume],
                cwd=self._home,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                encoding="utf-8",
                errors="replace",
                start_new_session=True,
            )
        except OSError as exc:
            raise AgentError(f"Could not start {self._command[0]}: {exc}") from exc
        return self._process

    def _send(self, process: subprocess.Popen[str], text: str) -> None:
        message = {"event": "user", "message": {"role": "user", "content": text}}
        if process.stdin is None:
            raise AgentError("The interviewer cannot receive messages.")
        try:
            process.stdin.write(json.dumps(message) + "\n")
            process.stdin.flush()
        except OSError as exc:
            raise AgentError("The interviewer stopped. Send your answer again.") from exc

    def _read_reply(self, process: subprocess.Popen[str]) -> str:
        if process.stdout is None:
            raise AgentError("The interviewer cannot send replies.")
        watchdog = Timer(self._turn_timeout, _kill_group, args=(process,))
        watchdog.daemon = True
        watchdog.start()
        last_message = "it closed without a reason"
        try:
            for line in process.stdout:
                result = _parse_result(line)
                if result is not None:
                    return self._finish_turn(result)
                if line.strip() and not line.startswith("{"):
                    last_message = line.strip()
        finally:
            watchdog.cancel()
        raise AgentError(f"The interviewer stopped before answering: {last_message}")

    def _finish_turn(self, result: dict[str, object]) -> str:
        reply = str(result.get("response") or "").strip()
        if result.get("status") != "SUCCESS":
            raise AgentError(str(result.get("error") or "The interviewer could not answer."))
        self._conversation_id = str(result["conversation_id"])
        if not reply:
            raise AgentError("The interviewer sent an empty reply. Send your answer again.")
        return reply

    def _stop(self) -> None:
        process = self._process
        if process is None:
            return
        _kill_group(process)
        process.wait()


def _parse_result(line: str) -> dict[str, object] | None:
    try:
        event: object = json.loads(line)
    except json.JSONDecodeError:
        return None
    if not isinstance(event, dict) or event.get("event") != "result":
        return None
    result = event.get("result")
    return result if isinstance(result, dict) else None


def _kill_group(process: subprocess.Popen[str]) -> None:
    if process.poll() is None:
        with suppress(ProcessLookupError, PermissionError):
            os.killpg(process.pid, signal.SIGKILL)
