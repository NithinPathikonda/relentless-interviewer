"""End-to-end integration tests for the coach CLI, strict decoding, and brief speed."""

import io
import json
import os
import subprocess
import sys
import time
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

import pytest

from coach import cli
from coach.adapters.sqlite import SQLiteUnitOfWork
from coach.domain.errors import StorageError, ValidationError
from coach.domain.models import (
    DimensionScore,
    ErrorType,
    Gap,
    QuestionResult,
    Report,
    Track,
)


def _valid_draft_dict(**overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "track": "sde",
        "topic": "../../x",
        "level": 3,
        "verdict": "Borderline hire",
        "overall_score": 3,
        "dimensions": [
            {"name": "Correctness", "score": 3, "evidence": "Core algorithm worked"},
            {"name": "Complexity", "score": 4, "evidence": "O(n) time and space"},
            {"name": "Communication", "score": 3, "evidence": "Clear walkthrough"},
        ],
        "summary": "Good intuition, missed edge cases.",
        "questions": [
            {
                "question": "Implement an LRU cache.",
                "answer_summary": "Used dict and doubly linked list.",
                "worked": ["O(1) get and put"],
                "missed": ["Capacity 1 eviction edge case"],
                "model_answer": "Update tail pointer on single-node eviction.",
                "score": 3,
                "confidence": 4,
            }
        ],
        "phrasing": [
            {"said": "It is basically constant", "stronger": "Each operation is O(1) average time"}
        ],
        "study_notes": ["Practice sentinel nodes"],
        "next_drills": ["LRU cache", "LFU cache", "Doubly linked list"],
        "gaps": [
            {
                "track": "sde",
                "topic": "Linked Lists",
                "subtopic": "Eviction pointers",
                "error_type": "missed-edge-case",
                "severity": 4,
                "detail": "Missed tail update at capacity 1",
            }
        ],
        "reviews": [],
    }
    base.update(overrides)
    return base


@dataclass(frozen=True, slots=True)
class _CliOutcome:
    returncode: int
    stdout: str
    stderr: str


def _invoke_cli(
    home: Path,
    args: list[str],
    *,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    stdin_text: str | None = None,
) -> _CliOutcome:
    monkeypatch.setenv("COACH_HOME", str(home))
    if stdin_text is not None:
        monkeypatch.setattr(sys, "stdin", io.StringIO(stdin_text))
    code = cli.main(args)
    captured = capsys.readouterr()
    return _CliOutcome(returncode=code, stdout=captured.out, stderr=captured.err)


def _run_cli_subprocess(
    home: Path,
    args: list[str],
    *,
    stdin_text: str | None = None,
) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ)
    env["COACH_HOME"] = str(home)
    return subprocess.run(
        [sys.executable, "-m", "coach.cli", *args],
        input=stdin_text,
        text=True,
        capture_output=True,
        env=env,
        check=False,
    )


def test_resolve_home_finds_pyproject_or_raises(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("COACH_HOME", raising=False)
    nested = tmp_path / "repo" / "a" / "b"
    nested.mkdir(parents=True)
    (tmp_path / "repo" / "pyproject.toml").write_text(
        '[project]\nname = "coach"\n',
        encoding="utf-8",
    )
    assert cli.resolve_home(nested) == (tmp_path / "repo").resolve()

    orphan = tmp_path / "elsewhere"
    orphan.mkdir()
    with pytest.raises(StorageError):
        cli.resolve_home(orphan)


def test_cli_add_repeat_pass_fail_and_due(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    home = tmp_path / "home"
    r1 = _invoke_cli(
        home,
        [
            "add",
            "--track",
            "sde",
            "--topic",
            "Graphs",
            "--subtopic",
            "Cycle Detection",
            "--error-type",
            "logic-error",
            "--severity",
            "3",
            "--detail",
            "Forgot recursion stack",
        ],
        monkeypatch=monkeypatch,
        capsys=capsys,
    )
    assert r1.returncode == 0, r1.stderr
    spot_id = json.loads(r1.stdout)["weak_spot"]["id"]

    r2 = _invoke_cli(
        home,
        [
            "add",
            "--track",
            "sde",
            "--topic",
            "  graphs ",
            "--subtopic",
            "cycle   detection",
            "--error-type",
            "concept-gap",
            "--severity",
            "5",
            "--detail",
            "Missed back-edge again",
        ],
        monkeypatch=monkeypatch,
        capsys=capsys,
    )
    assert r2.returncode == 0
    repeated = json.loads(r2.stdout)["weak_spot"]
    assert repeated["id"] == spot_id
    assert repeated["occurrences"] == 2
    assert repeated["severity"] == 5
    assert (home / "data" / "weak_spots.md").is_file()

    r_fail = _invoke_cli(home, ["fail", str(spot_id)], monkeypatch=monkeypatch, capsys=capsys)
    assert r_fail.returncode == 0
    assert json.loads(r_fail.stdout)["weak_spot"]["streak"] == 0

    r_pass = _invoke_cli(home, ["pass", str(spot_id)], monkeypatch=monkeypatch, capsys=capsys)
    assert r_pass.returncode == 0

    due = _invoke_cli(home, ["due", "--track", "sde"], monkeypatch=monkeypatch, capsys=capsys)
    assert due.returncode == 0
    assert json.loads(due.stdout)["due_spots"] == []


def test_cli_report_stdin_file_duplicate_brief_and_stats(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    home = tmp_path / "home"
    (home / "materials").mkdir(parents=True)
    (home / "materials" / "profile.md").write_text("# Target: Senior SDE\n", encoding="utf-8")
    (home / "materials" / "resume.pdf").write_bytes(b"%PDF-1.4")

    draft = json.dumps(_valid_draft_dict())
    rep1 = _run_cli_subprocess(home, ["report", "-"], stdin_text=draft)
    assert rep1.returncode == 0, rep1.stderr
    saved1 = json.loads(rep1.stdout)
    assert saved1["created"] is True
    report_path = Path(saved1["path"])
    assert report_path.parent == (home / "reports").resolve()
    assert report_path.is_file()

    rep2 = _invoke_cli(
        home,
        ["report", "-"],
        monkeypatch=monkeypatch,
        capsys=capsys,
        stdin_text=draft,
    )
    assert rep2.returncode == 0
    saved2 = json.loads(rep2.stdout)
    assert saved2["created"] is False
    assert saved2["path"] == saved1["path"]
    assert saved2["updated_spots"] == []

    draft_file = tmp_path / "draft.json"
    draft_file.write_text(json.dumps(_valid_draft_dict(topic="System Design")), encoding="utf-8")
    rep3 = _invoke_cli(home, ["report", str(draft_file)], monkeypatch=monkeypatch, capsys=capsys)
    assert rep3.returncode == 0
    assert json.loads(rep3.stdout)["created"] is True

    brief = _invoke_cli(
        home,
        ["brief", "--track", "sde", "--limit", "5"],
        monkeypatch=monkeypatch,
        capsys=capsys,
    )
    assert brief.returncode == 0
    brief_data = json.loads(brief.stdout)
    assert brief_data["has_profile"] is True
    assert brief_data["material_files"] == ["profile.md", "resume.pdf"]
    assert brief_data["suggested_level"] == 3
    assert brief_data["recent_questions"] == ["Implement an LRU cache."]

    stats = _invoke_cli(home, ["stats"], monkeypatch=monkeypatch, capsys=capsys)
    assert stats.returncode == 0
    stats_data = json.loads(stats.stdout)
    assert stats_data["counts"]["open"] == 1
    assert len(stats_data["recent_by_track"]["sde"]) == 2


def _bad_draft_cases() -> list[tuple[dict[str, object], str]]:
    cases: list[tuple[dict[str, object], str]] = []

    d_extra = _valid_draft_dict()
    d_extra["extra_key"] = 1
    cases.append((d_extra, "extra_key"))

    d_missing = _valid_draft_dict()
    d_missing.pop("summary")
    cases.append((d_missing, "summary"))

    d_bool_level = _valid_draft_dict(level=True)
    cases.append((d_bool_level, "level"))

    d_gap_sev = _valid_draft_dict(
        gaps=[
            {
                "track": "sde",
                "topic": "Linked Lists",
                "subtopic": "Eviction pointers",
                "error_type": "missed-edge-case",
                "severity": True,
                "detail": "Missed tail update",
            }
        ]
    )
    cases.append((d_gap_sev, "gaps[0].severity"))

    d_gap_extra = _valid_draft_dict(
        gaps=[
            {
                "track": "sde",
                "topic": "Linked Lists",
                "error_type": "missed-edge-case",
                "severity": 4,
                "detail": "Missed tail update",
                "bogus": "x",
            }
        ]
    )
    cases.append((d_gap_extra, "gaps[0].bogus"))

    d_gap_missing = _valid_draft_dict(
        gaps=[
            {
                "track": "sde",
                "topic": "Linked Lists",
                "error_type": "missed-edge-case",
                "severity": 4,
            }
        ]
    )
    cases.append((d_gap_missing, "gaps[0].detail"))

    d_dim_bool = _valid_draft_dict(
        dimensions=[
            {"name": "Correctness", "score": False, "evidence": "e1"},
            {"name": "Complexity", "score": 4, "evidence": "e2"},
            {"name": "Communication", "score": 3, "evidence": "e3"},
        ]
    )
    cases.append((d_dim_bool, "dimensions[0].score"))

    d_q_worked = _valid_draft_dict(
        questions=[
            {
                "question": "Q1",
                "answer_summary": "A1",
                "worked": "not-a-list",
                "missed": [],
                "model_answer": "M1",
                "score": 3,
                "confidence": None,
            }
        ]
    )
    cases.append((d_q_worked, "questions[0].worked"))

    d_phrasing = _valid_draft_dict(phrasing=[{"said": "uh"}])
    cases.append((d_phrasing, "phrasing[0].stronger"))

    d_review = _valid_draft_dict(reviews=[{"weak_spot_id": True, "passed": True}])
    cases.append((d_review, "reviews[0].weak_spot_id"))

    return cases


@pytest.mark.parametrize(("draft", "expected_field"), _bad_draft_cases())
def test_strict_json_decoding_reports_exact_field_path(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    draft: dict[str, object],
    expected_field: str,
) -> None:
    home = tmp_path / "home"
    res = _invoke_cli(
        home,
        ["report", "-"],
        monkeypatch=monkeypatch,
        capsys=capsys,
        stdin_text=json.dumps(draft),
    )
    assert res.returncode == cli.EXIT_VALIDATION
    err = json.loads(res.stderr)["error"]
    assert err["type"] == "ValidationError"
    assert err["field"] == expected_field


def test_cli_every_exit_code_and_rollback_on_unwritable_reports(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    home = tmp_path / "home"
    home.mkdir()

    # Exit 2: invalid CLI arguments and invalid JSON
    bad_args = _invoke_cli(
        home, ["add", "--track", "unknown"], monkeypatch=monkeypatch, capsys=capsys
    )
    assert bad_args.returncode == cli.EXIT_VALIDATION
    assert json.loads(bad_args.stderr)["error"]["type"] == "ValidationError"

    bad_json = _invoke_cli(
        home, ["report", "-"], monkeypatch=monkeypatch, capsys=capsys, stdin_text="{broken"
    )
    assert bad_json.returncode == cli.EXIT_VALIDATION

    bad_int = _invoke_cli(home, ["pass", "abc"], monkeypatch=monkeypatch, capsys=capsys)
    assert bad_int.returncode == cli.EXIT_VALIDATION
    assert json.loads(bad_int.stderr)["error"]["field"] == "id"

    # Exit 3: not found (missing weak spot id and missing draft file)
    missing_id = _invoke_cli(home, ["pass", "999"], monkeypatch=monkeypatch, capsys=capsys)
    assert missing_id.returncode == cli.EXIT_NOT_FOUND
    assert json.loads(missing_id.stderr)["error"]["type"] == "NotFoundError"

    missing_file = _invoke_cli(
        home, ["report", str(tmp_path / "nope.json")], monkeypatch=monkeypatch, capsys=capsys
    )
    assert missing_file.returncode == cli.EXIT_NOT_FOUND

    # Exit 4: rollback when report file cannot be written (block reports dir with a regular file)
    (home / "reports").write_text("blocker", encoding="utf-8")
    blocked_rep = _invoke_cli(
        home,
        ["report", "-"],
        monkeypatch=monkeypatch,
        capsys=capsys,
        stdin_text=json.dumps(_valid_draft_dict()),
    )
    assert blocked_rep.returncode == cli.EXIT_STORAGE
    assert json.loads(blocked_rep.stderr)["error"]["type"] == "StorageError"
    # Verify weak spot from the failed report was rolled back
    stats = _invoke_cli(home, ["stats"], monkeypatch=monkeypatch, capsys=capsys)
    assert json.loads(stats.stdout)["counts"]["open"] == 0

    # Exit 4: damaged database
    damaged_home = tmp_path / "damaged"
    (damaged_home / "data").mkdir(parents=True)
    (damaged_home / "data" / "coach.db").write_bytes(b"corrupt")
    damaged = _invoke_cli(damaged_home, ["stats"], monkeypatch=monkeypatch, capsys=capsys)
    assert damaged.returncode == cli.EXIT_STORAGE
    assert (damaged_home / "data" / "coach.db").read_bytes() == b"corrupt"

    # Exit 0, 1, 5 for coach run
    cases = tmp_path / "cases.json"
    cases.write_text(
        json.dumps({"function": "double", "cases": [{"args": [3], "expected": 6}]}),
        encoding="utf-8",
    )
    good_sol = tmp_path / "good.py"
    good_sol.write_text("def double(x):\n    return x * 2\n", encoding="utf-8")
    bad_sol = tmp_path / "bad.py"
    bad_sol.write_text("def double(x):\n    return x + 1\n", encoding="utf-8")

    run_ok = _invoke_cli(
        home, ["run", str(good_sol), str(cases)], monkeypatch=monkeypatch, capsys=capsys
    )
    assert run_ok.returncode == cli.EXIT_OK
    assert json.loads(run_ok.stdout)["passed"] == 1

    run_fail = _invoke_cli(
        home, ["run", str(bad_sol), str(cases)], monkeypatch=monkeypatch, capsys=capsys
    )
    assert run_fail.returncode == cli.EXIT_RUN_FAILED
    assert json.loads(run_fail.stdout)["passed"] == 0

    run_err = _invoke_cli(
        home,
        ["run", str(tmp_path / "missing.py"), str(cases)],
        monkeypatch=monkeypatch,
        capsys=capsys,
    )
    assert run_err.returncode == cli.EXIT_RUNNER
    assert json.loads(run_err.stderr)["error"]["type"] == "RunnerError"

    run_bad_timeout = _invoke_cli(
        home,
        ["run", str(good_sol), str(cases), "--timeout", "abc"],
        monkeypatch=monkeypatch,
        capsys=capsys,
    )
    assert run_bad_timeout.returncode == cli.EXIT_RUNNER


def test_weak_spot_markdown_failure_warns_without_failing_command(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    home = tmp_path / "home"
    # Make data/weak_spots.md a directory so atomic replace onto it fails with OSError
    (home / "data" / "weak_spots.md").mkdir(parents=True)

    res = _invoke_cli(
        home,
        [
            "add",
            "--track",
            "sde",
            "--topic",
            "Trees",
            "--error-type",
            "concept-gap",
            "--severity",
            "4",
            "--detail",
            "Missed balancing rotation",
        ],
        monkeypatch=monkeypatch,
        capsys=capsys,
    )
    assert res.returncode == cli.EXIT_OK
    assert json.loads(res.stdout)["weak_spot"]["topic"] == "Trees"
    assert "Warning:" in res.stderr

    # Database commit still succeeded
    stats = _invoke_cli(home, ["stats"], monkeypatch=monkeypatch, capsys=capsys)
    assert stats.returncode == cli.EXIT_OK
    assert json.loads(stats.stdout)["counts"]["open"] == 1


def test_coach_brief_meets_300ms_speed_target_with_1000_spots_and_200_reports(
    tmp_path: Path,
) -> None:
    home = tmp_path / "perf"
    uow = SQLiteUnitOfWork(home / "data" / "coach.db")
    try:
        base = date(2025, 1, 1)
        tracks = tuple(Track)
        with uow:
            for i in range(1000):
                uow.weak_spots.add(
                    Gap(
                        track=tracks[i % len(tracks)],
                        topic=f"Topic {i}",
                        subtopic=f"Sub {i % 7}",
                        error_type=ErrorType.CONCEPT_GAP,
                        severity=(i % 5) + 1,
                        detail=f"Detail for item {i}",
                    ),
                    base + timedelta(days=i % 30),
                )
            for i in range(200):
                track = tracks[i % len(tracks)]
                rep = Report(
                    track=track,
                    topic=f"Session {i}",
                    level=(i % 5) + 1,
                    verdict="Hire",
                    overall_score=(i % 5) + 1,
                    dimensions=(
                        DimensionScore(name="A", score=4, evidence="e1"),
                        DimensionScore(name="B", score=4, evidence="e2"),
                        DimensionScore(name="C", score=4, evidence="e3"),
                    ),
                    summary="Summary.",
                    questions=(
                        QuestionResult(
                            question=f"Question {i}",
                            answer_summary="Answer.",
                            worked=("Good",),
                            missed=(),
                            model_answer="Model.",
                            score=4,
                        ),
                    ),
                    next_drills=("D1", "D2", "D3"),
                )
                uow.reports.add(
                    f"digest-{i:04d}",
                    str(home / "reports" / f"r-{i}.md"),
                    rep,
                    base + timedelta(days=i),
                )
    finally:
        uow.close()

    # Best of five runs must finish under 300 ms
    timings_ms: list[float] = []
    for _ in range(5):
        start = time.perf_counter()
        res = _run_cli_subprocess(home, ["brief", "--track", "sde"])
        elapsed_ms = (time.perf_counter() - start) * 1000.0
        assert res.returncode == 0, res.stderr
        timings_ms.append(elapsed_ms)

    assert min(timings_ms) < 300.0, f"Best of 5 brief runs took {min(timings_ms):.1f} ms"


@pytest.mark.parametrize("field", ["phrasing", "study_notes", "gaps", "reviews"])
def test_report_rejects_omitted_list_so_nothing_is_lost_silently(field: str) -> None:
    draft = _valid_draft_dict()
    del draft[field]
    with pytest.raises(ValidationError) as caught:
        cli.decode_report(draft)
    assert caught.value.field == field


def test_report_rejects_omitted_nested_fields() -> None:
    draft = json.loads(json.dumps(_valid_draft_dict()))
    del draft["gaps"][0]["subtopic"]
    with pytest.raises(ValidationError) as caught:
        cli.decode_report(draft)
    assert caught.value.field == "gaps[0].subtopic"

    draft = json.loads(json.dumps(_valid_draft_dict()))
    del draft["questions"][0]["confidence"]
    with pytest.raises(ValidationError) as caught:
        cli.decode_report(draft)
    assert caught.value.field == "questions[0].confidence"


def test_unusual_input_gives_a_clean_validation_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    not_utf8 = tmp_path / "draft.json"
    not_utf8.write_bytes(b"\xff")
    surrogate = tmp_path / "surrogate.json"
    surrogate.write_text(json.dumps(_valid_draft_dict(summary="\ud800")), encoding="utf-8")
    huge = "99999999999999999999"

    for args in (
        ["report", str(not_utf8)],
        ["report", str(surrogate)],
        ["pass", huge],
        ["due", "--limit", huge],
    ):
        outcome = _invoke_cli(tmp_path, args, monkeypatch=monkeypatch, capsys=capsys)
        assert outcome.returncode == cli.EXIT_VALIDATION, args
        assert json.loads(outcome.stderr)["error"]["type"] == "ValidationError"
