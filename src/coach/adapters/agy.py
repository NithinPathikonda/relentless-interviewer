"""Talks to the Antigravity CLI: one open conversation, plus plan models and limits."""

import json
import os
import re
import signal
import subprocess
from collections.abc import Sequence
from contextlib import suppress
from pathlib import Path
from threading import Lock, Timer

from coach.domain.errors import AgentError
from coach.ports import ModelOption, Reply, UsageLimit

DEFAULT_COMMAND = (
    "agy",
    "--input-format",
    "stream-json",
    "--output-format",
    "stream-json",
    "--mode",
    "auto",
    "--sandbox",
)
# The fastest model in a side-by-side test of spoken follow-ups; long pauses ruin an interview.
DEFAULT_MODEL = "gemini-helium-low"
DEFAULT_TURN_TIMEOUT_SECONDS = 300.0
ACCOUNT_TIMEOUT_SECONDS = 30.0

_MODEL_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")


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
        self._model = DEFAULT_MODEL

    @property
    def model(self) -> str:
        """Id of the model in use."""
        return self._model

    def use_model(self, model: str) -> None:
        """Restart with another model and resume the same conversation."""
        if not _MODEL_ID.fullmatch(model):
            raise AgentError("Choose a model from the list.")
        if not self._turn.acquire(blocking=False):
            raise AgentError("Wait for the answer before changing the model.")
        try:
            if model != self._model:
                self._stop()
                self._model = model
            self._running_process()
        finally:
            self._turn.release()

    def start(self) -> None:
        """Start the process early so the first question does not wait for it."""
        with self._turn:
            self._running_process()

    def ask(self, text: str) -> Reply:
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
            self._process = subprocess.Popen(  # noqa: S603 - no shell; the model id is validated
                [*self._command, "--model", self._model, *resume],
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

    def _read_reply(self, process: subprocess.Popen[str]) -> Reply:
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

    def _finish_turn(self, result: dict[str, object]) -> Reply:
        reply = str(result.get("response") or "").strip()
        if result.get("status") != "SUCCESS":
            raise AgentError(str(result.get("error") or "The interviewer could not answer."))
        self._conversation_id = str(result["conversation_id"])
        if not reply:
            raise AgentError("The interviewer sent an empty reply. Send your answer again.")
        return Reply(text=reply, total_tokens=_total_tokens(result))

    def _stop(self) -> None:
        process = self._process
        if process is None:
            return
        _kill_group(process)
        process.wait()


class AgyAccount:
    """Reads the plan's models and limits. These commands use no tokens."""

    def __init__(self, home: Path, *, command: Sequence[str] = ("agy",)) -> None:
        """Configure the project folder and command."""
        self._home = home
        self._command = tuple(command)

    def models(self) -> tuple[ModelOption, ...]:
        """List the models that can be selected."""
        rows = [line.split("\t") for line in self._run("models").splitlines()]
        return tuple(
            ModelOption(id=row[0].strip(), label=row[1].strip())
            for row in rows
            if len(row) == 2 and _MODEL_ID.fullmatch(row[0].strip())  # noqa: PLR2004 - id, label
        )

    def limits(self) -> tuple[UsageLimit, ...]:
        """Return what is left of each limit now."""
        try:
            groups = json.loads(self._run("usage", "--json"))["command"]["data"]["groups"]
            return tuple(
                UsageLimit(
                    models=str(group["description"]),
                    window=str(bucket["window"]),
                    remaining_percent=int(float(bucket["remaining_fraction"]) * 100),
                    resets_at=bucket.get("reset_time"),
                )
                for group in groups
                for bucket in group["buckets"]
            )
        except (ValueError, KeyError, TypeError) as exc:
            raise AgentError("Antigravity did not report your limits.") from exc

    def _run(self, *args: str) -> str:
        try:
            result = subprocess.run(  # noqa: S603 - fixed commands, no shell
                [*self._command, *args],
                cwd=self._home,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                check=True,
                encoding="utf-8",
                errors="replace",
                timeout=ACCOUNT_TIMEOUT_SECONDS,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            raise AgentError(f"Could not read your Antigravity {args[0]}.") from exc
        return result.stdout


def _total_tokens(result: dict[str, object]) -> int:
    usage = result.get("usage")
    total = usage.get("total_tokens") if isinstance(usage, dict) else None
    return total if isinstance(total, int) else 0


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
