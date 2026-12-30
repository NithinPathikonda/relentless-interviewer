"""Local web server connecting the interview room page to the interviewer."""

import json
import secrets
from contextlib import suppress
from dataclasses import asdict
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from coach.domain.errors import AgentError, ValidationError
from coach.ports import Interviewer, ModelAccount, RepoLibrary, Speaker

HOST = "127.0.0.1"
DEFAULT_PORT = 8765
MAX_BODY_BYTES = 64 * 1024
TOKEN_PLACEHOLDER = "__ROOM_TOKEN__"  # noqa: S105 - marker replaced by a random token
TOKEN_HEADER = "X-Room-Token"  # noqa: S105 - header name, not a secret

_PAGES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/room.css": ("room.css", "text/css; charset=utf-8"),
    "/room.js": ("room.js", "text/javascript; charset=utf-8"),
    "/icon.svg": ("icon.svg", "image/svg+xml; charset=utf-8"),
}
_SECURITY_HEADERS = {
    "Content-Security-Policy": (
        "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; "
        "connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
    ),
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
}


class RoomServer(ThreadingHTTPServer):
    """Serves the room page and passes messages to one interviewer."""

    daemon_threads = True

    def __init__(  # noqa: PLR0913, PLR0917 - one argument per collaborator
        self,
        room_dir: Path,
        interviewer: Interviewer,
        repos: RepoLibrary,
        account: ModelAccount,
        speaker: Speaker,
        port: int = DEFAULT_PORT,
    ) -> None:
        """Listen on this computer only, with a fresh secret for the page."""
        self.room_dir = room_dir
        self.interviewer = interviewer
        self.repos = repos
        self.account = account
        self.speaker = speaker
        self.token = secrets.token_urlsafe(32)
        super().__init__((HOST, port), _RoomHandler)

    @property
    def url(self) -> str:
        """Address to open in the browser."""
        return f"http://{HOST}:{self.server_port}/"


class _RoomHandler(BaseHTTPRequestHandler):
    server: RoomServer

    def do_GET(self) -> None:
        if self.path in {"/api/models", "/api/limits"}:
            self._report_account()
            return
        if self.path == "/api/voice":
            self._report_voice()
            return
        page = _PAGES.get(self.path)
        if not self._has_local_host() or page is None:
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})
            return
        name, content_type = page
        try:
            text = (self.server.room_dir / name).read_text(encoding="utf-8")
        except OSError:
            self._send_json(HTTPStatus.NOT_FOUND, {"error": f"room/{name} is missing"})
            return
        body = text.replace(TOKEN_PLACEHOLDER, self.server.token).encode()
        self._send(HTTPStatus.OK, content_type, body)

    def _report_account(self) -> None:
        if not self._is_from_our_page():
            self._send_json(HTTPStatus.FORBIDDEN, {"error": "Reload the page and try again."})
            return
        payload: dict[str, object]
        try:
            if self.path == "/api/models":
                models = [asdict(model) for model in self.server.account.models()]
                payload = {"models": models, "selected": self.server.interviewer.model}
            else:
                payload = {"limits": [asdict(limit) for limit in self.server.account.limits()]}
        except AgentError as exc:
            self._send_json(HTTPStatus.BAD_GATEWAY, {"error": exc.message})
            return
        self._send_json(HTTPStatus.OK, payload)

    def do_POST(self) -> None:
        if not self._is_from_our_page():
            self.close_connection = True
            self._send_json(HTTPStatus.FORBIDDEN, {"error": "Reload the page and try again."})
            return
        if self.path == "/api/reset":
            self._reset()
        elif self.path == "/api/message":
            self._answer_message()
        elif self.path == "/api/model":
            self._change_model()
        elif self.path == "/api/repo":
            self._copy_repo()
        elif self.path in {"/api/voice", "/api/voice/wake", "/api/voice/sleep"}:
            self._control_voice()
        elif self.path == "/api/speech":
            self._speak()
        else:
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})

    def _report_voice(self) -> None:
        if not self._is_from_our_page():
            self._send_json(HTTPStatus.FORBIDDEN, {"error": "Reload the page and try again."})
            return
        self._send_json(HTTPStatus.OK, asdict(self.server.speaker.status()))

    def _control_voice(self) -> None:
        body = self._read_object()
        if body is None:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Send a JSON object."})
            return
        if self.path == "/api/voice/wake":
            self.server.speaker.wake()
        elif self.path == "/api/voice/sleep":
            self.server.speaker.sleep()
        elif isinstance(enabled := body.get("enabled"), bool):
            self.server.speaker.set_enabled(enabled)
        else:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Say whether the voice is on."})
            return
        self._send_json(HTTPStatus.OK, asdict(self.server.speaker.status()))

    def _speak(self) -> None:
        """Stream audio as length-prefixed pieces; an empty piece means it is complete."""
        body = self._read_object() or {}
        values = [body.get(name) for name in ("text", "voice", "style", "pace")]
        text, voice, style, pace = (v.strip() if isinstance(v, str) else "" for v in values)
        try:
            pieces = self.server.speaker.speak(text, voice, style, pace)
            first = next(pieces, b"")
        except ValidationError as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc.message)})
            return
        except AgentError as exc:
            self._send_json(HTTPStatus.SERVICE_UNAVAILABLE, {"error": exc.message})
            return
        # No length is known in advance, so the closing connection ends the response.
        try:
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "application/octet-stream")
            for name, value in _SECURITY_HEADERS.items():
                self.send_header(name, value)
            self.end_headers()
            piece = first
            with suppress(AgentError):
                while piece:
                    self.wfile.write(len(piece).to_bytes(4, "big") + piece)
                    piece = next(pieces, b"")
                self.wfile.write(bytes(4))
        except ConnectionError:
            self.close_connection = True
        finally:
            pieces.close()

    def _reset(self) -> None:
        try:
            self.server.interviewer.reset()
        except AgentError as exc:
            self._send_json(HTTPStatus.BAD_GATEWAY, {"error": exc.message})
            return
        self._send_json(HTTPStatus.OK, {"ok": True})

    def _change_model(self) -> None:
        try:
            self.server.interviewer.use_model(self._read_text() or "")
        except AgentError as exc:
            self._send_json(HTTPStatus.BAD_GATEWAY, {"error": exc.message})
            return
        self._send_json(HTTPStatus.OK, {"selected": self.server.interviewer.model})

    def _copy_repo(self) -> None:
        source = self._read_text()
        if source is None:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Enter a repository first."})
            return
        try:
            copy = self.server.repos.fetch(source)
        except ValidationError as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": f"The repository {exc.message}."})
            return
        self._send_json(HTTPStatus.OK, {"name": copy.name})

    def _answer_message(self) -> None:
        text = self._read_text()
        if text is None:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Send a message with some text."})
            return
        try:
            reply = self.server.interviewer.ask(text)
        except AgentError as exc:
            self._send_json(HTTPStatus.BAD_GATEWAY, {"error": exc.message})
            return
        self._send_json(HTTPStatus.OK, {"reply": reply.text, "total_tokens": reply.total_tokens})

    def _read_text(self) -> str | None:
        body = self._read_object()
        text = None if body is None else body.get("text")
        return text.strip() or None if isinstance(text, str) else None

    def _read_object(self) -> dict[str, object] | None:
        length = self.headers.get("Content-Length", "")
        if not length.isdecimal() or int(length) > MAX_BODY_BYTES:
            self.close_connection = True
            return None
        try:
            body: object = json.loads(self.rfile.read(int(length)))
        except ValueError:
            return None
        return body if isinstance(body, dict) else None

    def _has_local_host(self) -> bool:
        """Reject other host names, which a hostile site could point at this computer."""
        return self.headers.get("Host") == f"{HOST}:{self.server.server_port}"

    def _is_from_our_page(self) -> bool:
        """Block other websites: the agent behind this server can run commands."""
        origin = self.headers.get("Origin")
        token = self.headers.get(TOKEN_HEADER, "")
        return (
            self._has_local_host()
            and origin in {None, f"http://{HOST}:{self.server.server_port}"}
            and secrets.compare_digest(token.encode(), self.server.token.encode())
        )

    def _send_json(self, status: HTTPStatus, payload: dict[str, object]) -> None:
        self._send(status, "application/json", json.dumps(payload).encode())

    def _send(self, status: HTTPStatus, content_type: str, body: bytes) -> None:
        try:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            for name, value in _SECURITY_HEADERS.items():
                self.send_header(name, value)
            self.end_headers()
            self.wfile.write(body)
        except ConnectionError:
            self.close_connection = True

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002 - inherited name
        """Stay quiet so answers and addresses are not written to the terminal."""
