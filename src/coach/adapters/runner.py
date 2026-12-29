"""Subprocess-based code runner for evaluating candidate solutions against test cases."""

import json
import math
import os
import re
import signal
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

from coach.domain.errors import RunnerError

DEFAULT_TIMEOUT_SECONDS = 10.0

_TEST_CASES_HEADING = re.compile(r"^##\s+Test cases\s*$", re.MULTILINE)
_NEXT_H2_HEADING = re.compile(r"^##\s+", re.MULTILINE)
_JSON_CODE_BLOCK = re.compile(r"```json\s*\n(.*?)\n```", re.DOTALL)


@dataclass(frozen=True, slots=True, kw_only=True)
class CaseResult:
    """Outcome of executing a single test case."""

    index: int
    passed: bool
    expected: object
    actual: object
    error: str | None = None

    def to_dict(self) -> dict[str, object]:
        """Return a JSON-serializable representation of this case result."""
        return {
            "index": self.index,
            "passed": self.passed,
            "expected": self.expected,
            "actual": self.actual,
            "error": self.error,
        }


@dataclass(frozen=True, slots=True, kw_only=True)
class RunResult:
    """Aggregate result of running a solution against a test suite."""

    passed: int
    total: int
    cases: tuple[CaseResult, ...]
    error: str | None = None

    @property
    def all_passed(self) -> bool:
        """Return True only when no top-level error occurred and every case passed."""
        return self.error is None and self.passed == self.total

    def to_dict(self) -> dict[str, object]:
        """Return a JSON-serializable representation of the full run result."""
        return {
            "passed": self.passed,
            "total": self.total,
            "cases": [case.to_dict() for case in self.cases],
            "error": self.error,
        }


def _extract_markdown_cases_json(markdown: str, source: Path) -> str:
    heading = _TEST_CASES_HEADING.search(markdown)
    if heading is None:
        raise RunnerError(f"No '## Test cases' section found in {source}")

    section_start = heading.end()
    next_heading = _NEXT_H2_HEADING.search(markdown, section_start)
    section_end = next_heading.start() if next_heading else len(markdown)
    section = markdown[section_start:section_end]

    block = _JSON_CODE_BLOCK.search(section)
    if block is None:
        raise RunnerError(f"No ```json block found under '## Test cases' in {source}")
    return block.group(1)


def _load_cases_spec(cases_path: Path) -> dict[str, object]:
    if not cases_path.is_file():
        raise RunnerError(f"Cases file not found: {cases_path}")

    suffix = cases_path.suffix.lower()
    try:
        raw_text = cases_path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise RunnerError(f"Could not read cases file {cases_path}: {exc}") from exc

    if suffix == ".md":
        json_text = _extract_markdown_cases_json(raw_text, cases_path)
    elif suffix == ".json":
        json_text = raw_text
    else:
        raise RunnerError(f"Unsupported cases file type '{suffix}': expected .json or .md")

    try:
        parsed: object = json.loads(json_text)
    except json.JSONDecodeError as exc:
        raise RunnerError(f"Malformed JSON in cases file {cases_path}: {exc}") from exc

    return _validate_cases_spec(parsed, cases_path)


def _validate_cases_spec(parsed: object, source: Path) -> dict[str, object]:
    if not isinstance(parsed, dict):
        raise RunnerError(f"Cases spec in {source} must be a JSON object")

    func_name = parsed.get("function")
    if not isinstance(func_name, str) or not func_name.strip():
        raise RunnerError(f"Cases spec in {source} requires a non-empty string 'function'")

    unordered = parsed.get("unordered", False)
    if not isinstance(unordered, bool):
        raise RunnerError(f"Cases spec in {source} field 'unordered' must be a boolean")

    raw_cases = parsed.get("cases")
    if not isinstance(raw_cases, list) or not raw_cases:
        raise RunnerError(f"Cases spec in {source} requires a non-empty list 'cases'")

    validated_cases: list[dict[str, object]] = []
    for idx, case in enumerate(raw_cases):
        if not isinstance(case, dict):
            raise RunnerError(f"Case {idx} in {source} must be an object")
        args = case.get("args")
        if not isinstance(args, list):
            raise RunnerError(f"Case {idx} in {source} requires a list 'args'")
        if "expected" not in case:
            raise RunnerError(f"Case {idx} in {source} is missing 'expected'")
        validated_cases.append({"args": args, "expected": case["expected"]})

    return {
        "function": func_name.strip(),
        "unordered": unordered,
        "cases": validated_cases,
    }


def _validate_timeout(timeout: float) -> float:
    if isinstance(timeout, bool) or not isinstance(timeout, (int, float)):
        raise RunnerError("Timeout must be a positive number")
    value = float(timeout)
    if not math.isfinite(value) or value <= 0:
        raise RunnerError("Timeout must be a positive finite number")
    return value


def _kill_process_group(pgid: int) -> None:
    try:
        os.killpg(pgid, signal.SIGKILL)
    except ProcessLookupError, PermissionError:
        return


def _parse_worker_result(result_path: Path, total: int, returncode: int) -> RunResult:
    if not result_path.is_file():
        return RunResult(
            passed=0,
            total=total,
            cases=(),
            error=f"Solution exited abruptly (exit code {returncode})",
        )

    try:
        data = json.loads(result_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return RunResult(
            passed=0,
            total=total,
            cases=(),
            error=f"Worker produced unreadable result: {exc}",
        )

    cases = tuple(
        CaseResult(
            index=int(item["index"]),
            passed=bool(item["passed"]),
            expected=item["expected"],
            actual=item["actual"],
            error=item["error"],
        )
        for item in data["cases"]
    )
    return RunResult(
        passed=int(data["passed"]),
        total=int(data["total"]),
        cases=cases,
        error=data["error"],
    )


def run_solution(
    solution: Path,
    cases: Path,
    timeout: float = DEFAULT_TIMEOUT_SECONDS,
) -> RunResult:
    """Execute `solution` against `cases` in an isolated process group with a time limit."""
    limit = _validate_timeout(timeout)
    solution_path = Path(solution)
    cases_path = Path(cases)

    if not solution_path.is_file():
        raise RunnerError(f"Solution file not found: {solution_path}")

    spec = _load_cases_spec(cases_path)
    spec_cases = spec["cases"]
    total = len(spec_cases) if isinstance(spec_cases, list) else 0
    worker_path = Path(__file__).with_name("_solution_worker.py")

    with tempfile.TemporaryDirectory(prefix="coach-run-") as tmp_dir:
        tmp_path = Path(tmp_dir)
        spec_file = tmp_path / "spec.json"
        result_file = tmp_path / "result.json"
        spec_file.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")

        cmd = [
            sys.executable,
            "-I",
            "-B",
            str(worker_path),
            str(solution_path.resolve()),
            str(spec_file),
            str(result_file),
        ]
        proc = subprocess.Popen(  # noqa: S603 - launches isolated Python worker for local code testing
            cmd,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        pgid = proc.pid
        try:
            proc.wait(timeout=limit)
        except subprocess.TimeoutExpired:
            _kill_process_group(pgid)
            proc.wait()
            return RunResult(
                passed=0,
                total=total,
                cases=(),
                error=f"Timed out after {limit:g}s",
            )
        finally:
            if proc.poll() is None:
                _kill_process_group(pgid)
                proc.wait()

        return _parse_worker_result(result_file, total, proc.returncode)
