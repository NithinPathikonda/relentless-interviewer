"""Command-line interface and composition root for the interview coach."""

import argparse
import json
import os
import signal
import sys
import tomllib
import webbrowser
from collections.abc import Sequence
from datetime import date
from enum import StrEnum
from pathlib import Path
from typing import NoReturn

from coach.adapters.agy import AgyAccount, AgyInterviewer
from coach.adapters.markdown import MarkdownReportWriter, MarkdownWeakSpotWriter
from coach.adapters.repos import GitRepoLibrary
from coach.adapters.runner import DEFAULT_TIMEOUT_SECONDS, run_solution
from coach.adapters.sqlite import SQLiteUnitOfWork
from coach.adapters.voice import QwenSpeaker
from coach.domain.errors import (
    AgentError,
    CoachError,
    NotFoundError,
    RunnerError,
    StorageError,
    ValidationError,
)
from coach.domain.models import (
    MAX_STORED_INT,
    DimensionScore,
    ErrorType,
    Gap,
    Phrasing,
    QuestionResult,
    Report,
    Review,
    Track,
    WeakSpot,
    WeakSpotCounts,
)
from coach.room import DEFAULT_PORT, RoomServer
from coach.services.brief import DEFAULT_DUE_LIMIT, BriefService
from coach.services.reports import ReportService
from coach.services.weak_spots import WeakSpotService

EXIT_OK = 0
EXIT_RUN_FAILED = 1
EXIT_VALIDATION = 2
EXIT_NOT_FOUND = 3
EXIT_STORAGE = 4
EXIT_RUNNER = 5
EXIT_AGENT = 6
MAX_PORT = 65_535

_REPORT_REQUIRED = frozenset(
    {
        "track",
        "topic",
        "level",
        "verdict",
        "overall_score",
        "dimensions",
        "summary",
        "questions",
        "phrasing",
        "study_notes",
        "next_drills",
        "gaps",
        "reviews",
    }
)
_DIMENSION_REQUIRED = frozenset({"name", "score", "evidence"})
_QUESTION_REQUIRED = frozenset(
    {"question", "answer_summary", "worked", "missed", "model_answer", "score", "confidence"}
)
_PHRASING_REQUIRED = frozenset({"said", "stronger"})
_GAP_REQUIRED = frozenset({"track", "topic", "subtopic", "error_type", "severity", "detail"})
_REVIEW_REQUIRED = frozenset({"weak_spot_id", "passed"})


class SystemClock:
    """Provides the local system date."""

    def today(self) -> date:
        """Return today's local calendar date."""
        return date.today()


class FilesystemMaterialsReader:
    """Inspects the local `materials/` folder for session briefs."""

    def __init__(self, materials_dir: Path) -> None:
        """Bind the reader to the project's materials directory."""
        self._materials_dir = Path(materials_dir)

    def has_profile(self) -> bool:
        """Return True when `materials/profile.md` is a regular file."""
        return (self._materials_dir / "profile.md").is_file()

    def list_files(self) -> tuple[str, ...]:
        """Return sorted names of non-hidden files inside `materials/`."""
        if not self._materials_dir.is_dir():
            return ()
        return tuple(
            sorted(
                entry.name
                for entry in self._materials_dir.iterdir()
                if entry.is_file() and not entry.name.startswith(".")
            )
        )


def resolve_home(cwd: Path | None = None) -> Path:
    """Resolve COACH_HOME or the nearest parent directory containing coach's pyproject.toml."""
    env_home = os.environ.get("COACH_HOME")
    if env_home:
        return Path(env_home).expanduser().resolve()

    start = (Path.cwd() if cwd is None else cwd).resolve()
    for candidate in (start, *start.parents):
        pyproject = candidate / "pyproject.toml"
        if not pyproject.is_file():
            continue
        try:
            data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
        except OSError, tomllib.TOMLDecodeError:
            continue
        project = data.get("project")
        if isinstance(project, dict) and project.get("name") == "coach":
            return candidate

    raise StorageError(
        "Could not locate coach project root; set COACH_HOME or run inside the repository"
    )


def _join_path(prefix: str, field: str) -> str:
    if not prefix:
        return field
    if not field:
        return prefix
    if field.startswith("["):
        return f"{prefix}{field}"
    return f"{prefix}.{field}"


def _require_object(
    raw: object,
    path: str,
    required: frozenset[str],
) -> dict[str, object]:
    if not isinstance(raw, dict):
        raise ValidationError(path, "must be an object")
    for key in raw:
        if not isinstance(key, str) or key not in required:
            raise ValidationError(_join_path(path, str(key)), "unknown field")
    for key in sorted(required):
        if key not in raw:
            raise ValidationError(_join_path(path, key), "missing required field")
    return {str(k): v for k, v in raw.items()}


def _require_list(raw: object, path: str) -> list[object]:
    if not isinstance(raw, list):
        raise ValidationError(path, "must be a list")
    return raw


def _decode_enum[E: StrEnum](raw: object, enum_type: type[E], path: str) -> E:
    if not isinstance(raw, str):
        allowed = ", ".join(member.value for member in enum_type)
        raise ValidationError(path, f"must be one of: {allowed}")
    try:
        return enum_type(raw.strip())
    except ValueError as exc:
        allowed = ", ".join(member.value for member in enum_type)
        raise ValidationError(path, f"must be one of: {allowed}") from exc


def _decode_str(raw: object, path: str) -> str:
    if not isinstance(raw, str):
        raise ValidationError(path, "must be a string")
    return raw


def _decode_int(raw: object, path: str) -> int:
    if isinstance(raw, bool) or not isinstance(raw, int):
        raise ValidationError(path, "must be an integer")
    return raw


def _decode_bool(raw: object, path: str) -> bool:
    if not isinstance(raw, bool):
        raise ValidationError(path, "must be a boolean")
    return raw


def _decode_str_list(raw: object, path: str) -> tuple[str, ...]:
    items = _require_list(raw, path)
    return tuple(_decode_str(item, f"{path}[{idx}]") for idx, item in enumerate(items))


def _decode_dimension(raw: object, path: str) -> DimensionScore:
    obj = _require_object(raw, path, _DIMENSION_REQUIRED)
    name = _decode_str(obj["name"], _join_path(path, "name"))
    score = _decode_int(obj["score"], _join_path(path, "score"))
    evidence = _decode_str(obj["evidence"], _join_path(path, "evidence"))
    try:
        return DimensionScore(name=name, score=score, evidence=evidence)
    except ValidationError as exc:
        raise ValidationError(_join_path(path, exc.field), exc.message) from exc


def _decode_question(raw: object, path: str) -> QuestionResult:
    obj = _require_object(raw, path, _QUESTION_REQUIRED)
    conf_raw = obj["confidence"]
    confidence = None if conf_raw is None else _decode_int(conf_raw, _join_path(path, "confidence"))
    question = _decode_str(obj["question"], _join_path(path, "question"))
    answer_summary = _decode_str(obj["answer_summary"], _join_path(path, "answer_summary"))
    worked = _decode_str_list(obj["worked"], _join_path(path, "worked"))
    missed = _decode_str_list(obj["missed"], _join_path(path, "missed"))
    model_answer = _decode_str(obj["model_answer"], _join_path(path, "model_answer"))
    score = _decode_int(obj["score"], _join_path(path, "score"))
    try:
        return QuestionResult(
            question=question,
            answer_summary=answer_summary,
            worked=worked,
            missed=missed,
            model_answer=model_answer,
            score=score,
            confidence=confidence,
        )
    except ValidationError as exc:
        raise ValidationError(_join_path(path, exc.field), exc.message) from exc


def _decode_phrasing(raw: object, path: str) -> Phrasing:
    obj = _require_object(raw, path, _PHRASING_REQUIRED)
    said = _decode_str(obj["said"], _join_path(path, "said"))
    stronger = _decode_str(obj["stronger"], _join_path(path, "stronger"))
    try:
        return Phrasing(said=said, stronger=stronger)
    except ValidationError as exc:
        raise ValidationError(_join_path(path, exc.field), exc.message) from exc


def _decode_gap(raw: object, path: str) -> Gap:
    obj = _require_object(raw, path, _GAP_REQUIRED)
    track = _decode_enum(obj["track"], Track, _join_path(path, "track"))
    topic = _decode_str(obj["topic"], _join_path(path, "topic"))
    subtopic = _decode_str(obj["subtopic"], _join_path(path, "subtopic"))
    error_type = _decode_enum(obj["error_type"], ErrorType, _join_path(path, "error_type"))
    severity = _decode_int(obj["severity"], _join_path(path, "severity"))
    detail = _decode_str(obj["detail"], _join_path(path, "detail"))
    try:
        return Gap(
            track=track,
            topic=topic,
            subtopic=subtopic,
            error_type=error_type,
            severity=severity,
            detail=detail,
        )
    except ValidationError as exc:
        raise ValidationError(_join_path(path, exc.field), exc.message) from exc


def _decode_review(raw: object, path: str) -> Review:
    obj = _require_object(raw, path, _REVIEW_REQUIRED)
    weak_spot_id = _decode_int(obj["weak_spot_id"], _join_path(path, "weak_spot_id"))
    passed = _decode_bool(obj["passed"], _join_path(path, "passed"))
    try:
        return Review(weak_spot_id=weak_spot_id, passed=passed)
    except ValidationError as exc:
        raise ValidationError(_join_path(path, exc.field), exc.message) from exc


def decode_report(raw: object) -> Report:
    """Strictly decode a parsed JSON object into a validated Report domain model."""
    obj = _require_object(raw, "", _REPORT_REQUIRED)
    dimensions = tuple(
        _decode_dimension(item, f"dimensions[{idx}]")
        for idx, item in enumerate(_require_list(obj["dimensions"], "dimensions"))
    )
    questions = tuple(
        _decode_question(item, f"questions[{idx}]")
        for idx, item in enumerate(_require_list(obj["questions"], "questions"))
    )
    phrasing = tuple(
        _decode_phrasing(item, f"phrasing[{idx}]")
        for idx, item in enumerate(_require_list(obj["phrasing"], "phrasing"))
    )
    study_notes = _decode_str_list(obj["study_notes"], "study_notes")
    next_drills = _decode_str_list(obj["next_drills"], "next_drills")
    gaps = tuple(
        _decode_gap(item, f"gaps[{idx}]")
        for idx, item in enumerate(_require_list(obj["gaps"], "gaps"))
    )
    reviews = tuple(
        _decode_review(item, f"reviews[{idx}]")
        for idx, item in enumerate(_require_list(obj["reviews"], "reviews"))
    )

    return Report(
        track=_decode_enum(obj["track"], Track, "track"),
        topic=_decode_str(obj["topic"], "topic"),
        level=_decode_int(obj["level"], "level"),
        verdict=_decode_str(obj["verdict"], "verdict"),
        overall_score=_decode_int(obj["overall_score"], "overall_score"),
        dimensions=dimensions,
        summary=_decode_str(obj["summary"], "summary"),
        questions=questions,
        phrasing=phrasing,
        study_notes=study_notes,
        next_drills=next_drills,
        gaps=gaps,
        reviews=reviews,
    )


def _serialize_weak_spot(spot: WeakSpot) -> dict[str, object]:
    return {
        "id": spot.id,
        "track": spot.track.value,
        "topic": spot.topic,
        "subtopic": spot.subtopic,
        "error_type": spot.error_type.value,
        "severity": spot.severity,
        "detail": spot.detail,
        "occurrences": spot.occurrences,
        "streak": spot.streak,
        "status": spot.status.value,
        "next_review": spot.next_review.isoformat() if spot.next_review is not None else None,
        "created_on": spot.created_on.isoformat(),
        "updated_on": spot.updated_on.isoformat(),
    }


def _serialize_counts(counts: WeakSpotCounts) -> dict[str, object]:
    return {
        "open": counts.open,
        "closed": counts.closed,
        "by_track": {
            entry.track.value: {"open": entry.open, "closed": entry.closed}
            for entry in counts.by_track
        },
    }


class _CoachArgumentParser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        raise ValidationError("", message)


def _parse_int_arg(raw: str, field: str) -> int:
    try:
        value = int(raw)
    except ValueError as exc:
        raise ValidationError(field, "must be an integer") from exc
    if abs(value) > MAX_STORED_INT:
        raise ValidationError(field, "is too large")
    return value


def _build_parser() -> _CoachArgumentParser:
    parser = _CoachArgumentParser(prog="coach", description="Local interview coach bookkeeping.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    brief = subparsers.add_parser("brief", help="Build a pre-session brief.")
    brief.add_argument("--track", default=None)
    brief.add_argument("--limit", default=str(DEFAULT_DUE_LIMIT))

    report = subparsers.add_parser("report", help="Validate and save a JSON report draft.")
    report.add_argument("file", help="Path to JSON draft or '-' for stdin.")

    due = subparsers.add_parser("due", help="List due weak spots.")
    due.add_argument("--track", default=None)
    due.add_argument("--limit", default=None)

    add = subparsers.add_parser("add", help="Record a single weak spot.")
    add.add_argument("--track", required=True)
    add.add_argument("--topic", required=True)
    add.add_argument("--subtopic", default="")
    add.add_argument("--error-type", required=True)
    add.add_argument("--severity", required=True)
    add.add_argument("--detail", required=True)

    pass_cmd = subparsers.add_parser("pass", help="Record a passed review for a weak spot.")
    pass_cmd.add_argument("id")

    fail_cmd = subparsers.add_parser("fail", help="Record a failed review for a weak spot.")
    fail_cmd.add_argument("id")

    subparsers.add_parser("stats", help="Show weak-spot counts and recent progress.")

    run_cmd = subparsers.add_parser("run", help="Run a solution against test cases.")
    run_cmd.add_argument("solution")
    run_cmd.add_argument("cases")
    run_cmd.add_argument("--timeout", default=str(DEFAULT_TIMEOUT_SECONDS))

    repo = subparsers.add_parser("repo", help="Copy a repository to be interviewed on.")
    repo.add_argument("source", help="An https link or the full path of a local repository.")

    room = subparsers.add_parser("room", help="Open the voice interview page.")
    room.add_argument("--port", default=str(DEFAULT_PORT))
    room.add_argument("--no-open", action="store_true", help="Do not open the browser.")

    return parser


def _emit_warning(message: str) -> None:
    print(message, file=sys.stderr)


def _emit_json(payload: dict[str, object]) -> None:
    print(json.dumps(payload, ensure_ascii=False))


def _emit_error(exc: CoachError) -> int:
    error_body: dict[str, object] = {
        "type": type(exc).__name__,
        "message": exc.message,
    }
    if isinstance(exc, ValidationError) and exc.field:
        error_body["field"] = exc.field
    print(json.dumps({"error": error_body}, ensure_ascii=False), file=sys.stderr)

    if isinstance(exc, ValidationError):
        return EXIT_VALIDATION
    if isinstance(exc, NotFoundError):
        return EXIT_NOT_FOUND
    if isinstance(exc, StorageError):
        return EXIT_STORAGE
    if isinstance(exc, RunnerError):
        return EXIT_RUNNER
    if isinstance(exc, AgentError):
        return EXIT_AGENT
    return EXIT_STORAGE


def _read_report_draft(source: str) -> Report:
    try:
        if source == "-":
            raw_text = sys.stdin.read()
        else:
            path = Path(source)
            if not path.is_file():
                raise NotFoundError(f"Report file not found: {path}")
            raw_text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise ValidationError("", "report draft must be UTF-8 text") from exc
    except OSError as exc:
        raise StorageError(f"Could not read report draft {source}: {exc}") from exc

    try:
        parsed: object = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise ValidationError("", f"invalid JSON: {exc.msg}") from exc
    return decode_report(parsed)


def _cmd_run(args: argparse.Namespace) -> int:
    try:
        timeout = float(args.timeout)
    except ValueError as exc:
        raise RunnerError("Timeout must be a positive number") from exc
    result = run_solution(Path(args.solution), Path(args.cases), timeout=timeout)
    _emit_json(result.to_dict())
    return EXIT_OK if result.all_passed else EXIT_RUN_FAILED


def _repo_library(home: Path) -> GitRepoLibrary:
    return GitRepoLibrary(home / "materials" / "repos")


def _cmd_repo(args: argparse.Namespace, home: Path) -> int:
    copy = _repo_library(home).fetch(args.source)
    _emit_json({"name": copy.name, "path": str(copy)})
    return EXIT_OK


def _cmd_room(args: argparse.Namespace, home: Path) -> int:
    port = _parse_int_arg(args.port, "port")
    if not 0 <= port <= MAX_PORT:
        raise ValidationError("port", f"must be between 0 and {MAX_PORT}")
    # Closing the terminal window must also stop agy, just like Ctrl+C.
    for closing in (signal.SIGINT, signal.SIGHUP, signal.SIGTERM):
        signal.signal(closing, signal.default_int_handler)
    interviewer = AgyInterviewer(home)
    speaker = QwenSpeaker(home)
    try:
        server = RoomServer(
            home / "room", interviewer, _repo_library(home), AgyAccount(home), speaker, port
        )
    except OSError as exc:
        raise AgentError(
            f"Could not open port {port}: {exc.strerror}. "
            "The room may already be running; close it or use --port."
        ) from exc
    try:
        with server:
            interviewer.start()
            print(f"Interview room: {server.url}\nPress Ctrl+C to close it.", flush=True)
            if not args.no_open:
                webbrowser.open(server.url)
            server.serve_forever()
    except KeyboardInterrupt:
        print("\nInterview room closed.")
    finally:
        # A second Ctrl+C must not interrupt the cleanup and leave a process behind.
        for closing in (signal.SIGINT, signal.SIGHUP, signal.SIGTERM):
            signal.signal(closing, signal.SIG_IGN)
        speaker.close()
        interviewer.close()
    return EXIT_OK


def _cmd_brief(args: argparse.Namespace, uow: SQLiteUnitOfWork, home: Path) -> int:
    track = None if args.track is None else _decode_enum(args.track, Track, "track")
    limit = _parse_int_arg(args.limit, "limit")
    service = BriefService(
        uow=uow,
        clock=SystemClock(),
        materials=FilesystemMaterialsReader(home / "materials"),
    )
    brief = service.build(track=track, limit=limit)
    _emit_json(
        {
            "track": brief.track.value if brief.track is not None else None,
            "due_spots": [_serialize_weak_spot(spot) for spot in brief.due_spots],
            "counts": _serialize_counts(brief.counts),
            "suggested_level": brief.suggested_level,
            "recent_questions": list(brief.recent_questions),
            "has_profile": brief.has_profile,
            "material_files": list(brief.material_files),
        }
    )
    return EXIT_OK


def _cmd_report(args: argparse.Namespace, uow: SQLiteUnitOfWork, home: Path) -> int:
    draft = _read_report_draft(args.file)
    service = ReportService(
        uow=uow,
        clock=SystemClock(),
        report_writer=MarkdownReportWriter(home / "reports"),
        weak_spot_writer=MarkdownWeakSpotWriter(home / "data" / "weak_spots.md"),
        on_warning=_emit_warning,
    )
    saved = service.save(draft)
    _emit_json(
        {
            "path": str(saved.path),
            "created": saved.created,
            "updated_spots": [_serialize_weak_spot(spot) for spot in saved.updated_spots],
        }
    )
    return EXIT_OK


def _cmd_weak_spot_action(args: argparse.Namespace, uow: SQLiteUnitOfWork, home: Path) -> int:
    service = WeakSpotService(
        uow=uow,
        clock=SystemClock(),
        weak_spot_writer=MarkdownWeakSpotWriter(home / "data" / "weak_spots.md"),
        on_warning=_emit_warning,
    )
    if args.command == "due":
        track = None if args.track is None else _decode_enum(args.track, Track, "track")
        limit = None if args.limit is None else _parse_int_arg(args.limit, "limit")
        spots = service.due(track=track, limit=limit)
        _emit_json({"due_spots": [_serialize_weak_spot(spot) for spot in spots]})
        return EXIT_OK

    if args.command == "add":
        gap = Gap(
            track=_decode_enum(args.track, Track, "track"),
            topic=args.topic,
            subtopic=args.subtopic,
            error_type=_decode_enum(args.error_type, ErrorType, "error_type"),
            severity=_parse_int_arg(args.severity, "severity"),
            detail=args.detail,
        )
        spot = service.record(gap)
        _emit_json({"weak_spot": _serialize_weak_spot(spot)})
        return EXIT_OK

    if args.command in {"pass", "fail"}:
        review = Review(
            weak_spot_id=_parse_int_arg(args.id, "id"),
            passed=(args.command == "pass"),
        )
        spot = service.review(review)
        _emit_json({"weak_spot": _serialize_weak_spot(spot)})
        return EXIT_OK

    stats = service.stats()
    _emit_json(
        {
            "counts": _serialize_counts(stats.counts),
            "recent_by_track": {
                item.track.value: [
                    {
                        "created_on": pt.created_on.isoformat(),
                        "level": pt.level,
                        "overall_score": pt.overall_score,
                    }
                    for pt in item.recent
                ]
                for item in stats.recent_by_track
            },
        }
    )
    return EXIT_OK


def _dispatch(args: argparse.Namespace) -> int:
    if args.command == "run":
        return _cmd_run(args)

    home = resolve_home()
    if args.command == "room":
        return _cmd_room(args, home)
    if args.command == "repo":
        return _cmd_repo(args, home)
    uow = SQLiteUnitOfWork(home / "data" / "coach.db")
    try:
        if args.command == "brief":
            return _cmd_brief(args, uow, home)
        if args.command == "report":
            return _cmd_report(args, uow, home)
        return _cmd_weak_spot_action(args, uow, home)
    finally:
        uow.close()


def main(argv: Sequence[str] | None = None) -> int:
    """Run the coach CLI and return its process exit code."""
    parser = _build_parser()
    try:
        args = parser.parse_args(argv)
        return _dispatch(args)
    except CoachError as exc:
        return _emit_error(exc)


if __name__ == "__main__":
    raise SystemExit(main())
