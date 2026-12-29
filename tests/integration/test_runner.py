"""Integration tests for the subprocess code runner and all knowledge-base coding problems."""

import json
import os
import re
import sys
import time
from pathlib import Path
from typing import cast

import pytest

from coach.adapters import _solution_worker
from coach.adapters.runner import run_solution
from coach.domain.errors import RunnerError

REPO_ROOT = Path(__file__).resolve().parents[2]
CODING_KB_DIR = REPO_ROOT / "knowledge_base" / "coding"

_REF_SOLUTION_HEADING = re.compile(r"^##\s+Reference solution\s*$", re.MULTILINE)
_NEXT_H2 = re.compile(r"^##\s+", re.MULTILINE)
_PY_BLOCK = re.compile(r"```python\s*\n(.*?)\n```", re.DOTALL)


def _write_cases(tmp_path: Path, spec: dict[str, object]) -> Path:
    cases_path = tmp_path / "cases.json"
    cases_path.write_text(json.dumps(spec), encoding="utf-8")
    return cases_path


def _write_solution(tmp_path: Path, code: str) -> Path:
    sol_path = tmp_path / "solution.py"
    sol_path.write_text(code, encoding="utf-8")
    return sol_path


def _extract_reference_solution(problem_md: Path) -> str:
    text = problem_md.read_text(encoding="utf-8")
    heading = _REF_SOLUTION_HEADING.search(text)
    assert heading is not None, f"Missing '## Reference solution' in {problem_md}"
    after = heading.end()
    next_h2 = _NEXT_H2.search(text, after)
    section = text[after : next_h2.start()] if next_h2 else text[after:]
    block = _PY_BLOCK.search(section)
    assert block is not None, f"Missing python code block in {problem_md}"
    return block.group(1)


def test_correct_and_wrong_solutions_and_json_output(tmp_path: Path) -> None:
    cases = _write_cases(
        tmp_path,
        {
            "function": "add",
            "unordered": False,
            "cases": [
                {"args": [1, 2], "expected": 3},
                {"args": [-1, 5], "expected": 4},
            ],
        },
    )
    good = _write_solution(tmp_path, "def add(a, b):\n    return a + b\n")
    res = run_solution(good, cases)
    assert res.all_passed
    assert res.passed == 2
    assert res.total == 2
    assert res.error is None
    as_json = json.loads(json.dumps(res.to_dict()))
    assert as_json["passed"] == 2
    assert len(as_json["cases"]) == 2

    wrong = _write_solution(tmp_path, "def add(a, b):\n    return a - b\n")
    res_wrong = run_solution(wrong, cases)
    assert not res_wrong.all_passed
    assert res_wrong.passed == 0
    assert res_wrong.total == 2
    assert res_wrong.error is None
    assert res_wrong.cases[0].actual == -1
    assert res_wrong.cases[0].expected == 3


def test_exception_in_one_case_still_runs_others(tmp_path: Path) -> None:
    cases = _write_cases(
        tmp_path,
        {
            "function": "inv",
            "cases": [
                {"args": [2], "expected": 0.5},
                {"args": [0], "expected": 0.0},
                {"args": [4], "expected": 0.25},
            ],
        },
    )
    sol = _write_solution(tmp_path, "def inv(x):\n    return 1 / x\n")
    res = run_solution(sol, cases)
    assert res.error is None
    assert res.passed == 2
    assert res.total == 3
    assert res.cases[0].passed is True
    assert res.cases[1].passed is False
    assert res.cases[1].error is not None
    assert "ZeroDivisionError" in res.cases[1].error
    assert res.cases[2].passed is True


def test_syntax_error_and_missing_function(tmp_path: Path) -> None:
    cases = _write_cases(
        tmp_path,
        {"function": "solve", "cases": [{"args": [1], "expected": 1}]},
    )

    bad_syntax = _write_solution(tmp_path, "def solve(x:\n    return x\n")
    res_syntax = run_solution(bad_syntax, cases)
    assert res_syntax.passed == 0
    assert res_syntax.total == 1
    assert res_syntax.error is not None
    assert "SyntaxError" in res_syntax.error

    missing_fn = _write_solution(tmp_path, "def other(x):\n    return x\n")
    res_missing = run_solution(missing_fn, cases)
    assert res_missing.passed == 0
    assert res_missing.error is not None
    assert "solve" in res_missing.error


def test_infinite_loop_at_import_and_in_call_times_out(tmp_path: Path) -> None:
    cases = _write_cases(
        tmp_path,
        {"function": "solve", "cases": [{"args": [1], "expected": 1}]},
    )

    loop_import = _write_solution(tmp_path, "while True:\n    pass\n")
    res_import = run_solution(loop_import, cases, timeout=0.4)
    assert res_import.error is not None
    assert "Timed out" in res_import.error
    assert res_import.passed == 0
    assert res_import.total == 1

    loop_call = _write_solution(tmp_path, "def solve(x):\n    while True:\n        pass\n")
    res_call = run_solution(loop_call, cases, timeout=0.4)
    assert res_call.error is not None
    assert "Timed out" in res_call.error


def test_noisy_printing_and_sys_exit_and_os_exit(tmp_path: Path) -> None:
    cases = _write_cases(
        tmp_path,
        {"function": "solve", "cases": [{"args": [5], "expected": 10}]},
    )

    noisy = _write_solution(
        tmp_path,
        "def solve(x):\n"
        "    for _ in range(5000):\n"
        "        print('loud output ' * 40)\n"
        "    return x * 2\n",
    )
    res_noisy = run_solution(noisy, cases, timeout=5.0)
    assert res_noisy.all_passed
    assert res_noisy.passed == 1

    calls_sys_exit = _write_solution(
        tmp_path,
        "import sys\ndef solve(x):\n    sys.exit(0)\n",
    )
    res_sys_exit = run_solution(calls_sys_exit, cases)
    assert not res_sys_exit.all_passed
    assert res_sys_exit.cases[0].error is not None
    assert "SystemExit" in res_sys_exit.cases[0].error

    calls_os_exit = _write_solution(
        tmp_path,
        "import os\ndef solve(x):\n    os._exit(0)\n",
    )
    res_os_exit = run_solution(calls_os_exit, cases)
    assert res_os_exit.passed == 0
    assert res_os_exit.error is not None
    assert "exited abruptly" in res_os_exit.error


def test_hanging_child_process_is_killed_with_process_group(tmp_path: Path) -> None:
    pid_file = tmp_path / "child.pid"
    cases = _write_cases(
        tmp_path,
        {"function": "solve", "cases": [{"args": [], "expected": 1}]},
    )
    sol = _write_solution(
        tmp_path,
        "import subprocess, sys\n"
        "from pathlib import Path\n"
        "def solve():\n"
        "    child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'])\n"
        f"    Path({str(pid_file)!r}).write_text(str(child.pid), encoding='utf-8')\n"
        "    child.wait()\n"
        "    return 1\n",
    )

    res = run_solution(sol, cases, timeout=0.6)
    assert res.error is not None
    assert "Timed out" in res.error

    if pid_file.exists():
        child_pid = int(pid_file.read_text(encoding="utf-8").strip())
        # Give the OS a brief moment to finish tearing down the killed child.
        alive = True
        for _ in range(20):
            try:
                os.kill(child_pid, 0)
            except ProcessLookupError:
                alive = False
                break
            time.sleep(0.05)
        assert not alive, f"Child process {child_pid} survived process-group kill"


def test_tuple_list_equality_unordered_and_unserializable_return(tmp_path: Path) -> None:
    # Tuples equal lists (including nested)
    cases_ordered = _write_cases(
        tmp_path,
        {
            "function": "solve",
            "unordered": False,
            "cases": [{"args": [], "expected": [[1, 2], [3, 4]]}],
        },
    )
    sol_tuple = _write_solution(tmp_path, "def solve():\n    return ((1, 2), (3, 4))\n")
    assert run_solution(sol_tuple, cases_ordered).all_passed

    # Unordered ignores top-level order only, not inner order
    cases_unordered = _write_cases(
        tmp_path,
        {
            "function": "solve",
            "unordered": True,
            "cases": [{"args": [], "expected": [[1, 2], [3, 4]]}],
        },
    )
    sol_top_swapped = _write_solution(tmp_path, "def solve():\n    return [(3, 4), (1, 2)]\n")
    assert run_solution(sol_top_swapped, cases_unordered).all_passed

    sol_inner_swapped = _write_solution(tmp_path, "def solve():\n    return [[2, 1], [3, 4]]\n")
    assert not run_solution(sol_inner_swapped, cases_unordered).all_passed

    # Unserializable return value produces a valid JSON-ready failure without crashing
    cases_plain = _write_cases(
        tmp_path,
        {"function": "solve", "cases": [{"args": [], "expected": [1, 2]}]},
    )
    sol_custom = _write_solution(
        tmp_path,
        "class Box:\n"
        "    def __repr__(self):\n"
        "        return 'Box(custom)'\n"
        "def solve():\n"
        "    return Box()\n",
    )
    res_custom = run_solution(sol_custom, cases_plain)
    assert res_custom.error is None
    assert res_custom.passed == 0
    assert res_custom.cases[0].actual == "Box(custom)"
    json.dumps(res_custom.to_dict())


def test_runner_error_on_bad_inputs(tmp_path: Path) -> None:
    sol = _write_solution(tmp_path, "def f():\n    return 1\n")
    cases = _write_cases(
        tmp_path,
        {"function": "f", "cases": [{"args": [], "expected": 1}]},
    )

    with pytest.raises(RunnerError):
        run_solution(tmp_path / "missing.py", cases)

    with pytest.raises(RunnerError):
        run_solution(sol, tmp_path / "missing.json")

    with pytest.raises(RunnerError):
        run_solution(sol, cases, timeout=0)

    with pytest.raises(RunnerError):
        run_solution(sol, cases, timeout=cast(float, True))

    bad_json = tmp_path / "bad.json"
    bad_json.write_text("{not valid json", encoding="utf-8")
    with pytest.raises(RunnerError):
        run_solution(sol, bad_json)

    bad_md = tmp_path / "bad.md"
    bad_md.write_text("# Problem without test cases\n", encoding="utf-8")
    with pytest.raises(RunnerError):
        run_solution(sol, bad_md)

    md_no_json = tmp_path / "no_json.md"
    md_no_json.write_text("## Test cases\n\nNo code block here.\n", encoding="utf-8")
    with pytest.raises(RunnerError):
        run_solution(sol, md_no_json)

    unsupported = tmp_path / "cases.txt"
    unsupported.write_text("{}", encoding="utf-8")
    with pytest.raises(RunnerError):
        run_solution(sol, unsupported)

    bad_specs: list[object] = [
        [],
        {"function": "", "cases": [{"args": [], "expected": 1}]},
        {"function": "f", "unordered": "yes", "cases": [{"args": [], "expected": 1}]},
        {"function": "f", "cases": []},
        {"function": "f", "cases": ["not-a-dict"]},
        {"function": "f", "cases": [{"args": "not-a-list", "expected": 1}]},
        {"function": "f", "cases": [{"args": []}]},
    ]
    for idx, payload in enumerate(bad_specs):
        p = tmp_path / f"bad_spec_{idx}.json"
        p.write_text(json.dumps(payload), encoding="utf-8")
        with pytest.raises(RunnerError):
            run_solution(sol, p)


def test_worker_helpers_cover_edge_cases(tmp_path: Path) -> None:
    # bool vs int strictness and dict comparison
    assert not _solution_worker._matches_expected(True, 1, unordered=False)
    assert _solution_worker._matches_expected({"a": (1, 2)}, {"a": [1, 2]}, unordered=False)
    assert not _solution_worker._matches_expected({"a": 1}, {"b": 1}, unordered=False)
    assert not _solution_worker._matches_expected({"a": 1}, [1], unordered=False)
    assert not _solution_worker._matches_expected([1], 1, unordered=False)
    assert _solution_worker._matches_expected(
        [{"a": 1, "b": None}, {"a": 2, "b": 1.5}],
        [{"a": 2, "b": 1.5}, {"a": 1, "b": None}],
        unordered=True,
    )
    assert not _solution_worker._matches_expected([1, 2], [1], unordered=True)
    assert _solution_worker._matches_expected(5, 5, unordered=True)

    # Unhashable / custom objects in unordered fallback
    class _EqObj:
        def __init__(self, v: int) -> None:
            self.v = v

        def __eq__(self, other: object) -> bool:
            return other == self.v

        def __hash__(self) -> int:
            return hash(self.v)

    assert _solution_worker._matches_expected([_EqObj(2), _EqObj(1)], [1, 2], unordered=True)
    assert not _solution_worker._matches_expected([_EqObj(3)], [1], unordered=True)

    # JSON-safe serialization of special floats, circular refs, non-str dicts, bad repr
    assert _solution_worker._to_json_safe(float("inf")) == "inf"
    cyc: list[object] = []
    cyc.append(cyc)
    assert _solution_worker._to_json_safe(cyc) == ["<circular>"]
    assert _solution_worker._to_json_safe({1: "x"}) == "{1: 'x'}"
    assert _solution_worker._to_json_safe({"ok": [1, True, None]}) == {"ok": [1, True, None]}

    class _BadRepr:
        def __repr__(self) -> str:
            raise RuntimeError("boom")

    assert "unprintable" in str(_solution_worker._to_json_safe(_BadRepr()))

    # Capped stream and direct worker main invocation
    stream = _solution_worker._CappedStream(limit=10)
    assert stream.write("hello world!!!") == 14
    stream.flush()

    assert _solution_worker.main(["worker"]) == 2

    sol = _write_solution(
        tmp_path,
        "def f(x):\n    if x == 0:\n        raise ValueError('zero')\n    return x + 1\n",
    )
    spec_file = _write_cases(
        tmp_path,
        {
            "function": "f",
            "unordered": False,
            "cases": [
                {"args": [1], "expected": 2},
                {"args": [0], "expected": 1},
            ],
        },
    )
    result_file = tmp_path / "direct_result.json"
    orig_out, orig_err = sys.stdout, sys.stderr
    try:
        rc = _solution_worker.main(["worker", str(sol), str(spec_file), str(result_file)])
    finally:
        sys.stdout, sys.stderr = orig_out, orig_err
    assert rc == 0
    direct = json.loads(result_file.read_text(encoding="utf-8"))
    assert direct["passed"] == 1
    assert direct["total"] == 2

    # Missing function and syntax error directly via _execute_suite
    missing_res = _solution_worker._execute_suite(
        sol, {"function": "missing", "unordered": False, "cases": [{"args": [], "expected": 1}]}
    )
    assert "not found" in str(missing_res["error"])

    bad_sol = _write_solution(tmp_path, "def broken(:\n")
    syntax_res = _solution_worker._execute_suite(
        bad_sol, {"function": "broken", "unordered": False, "cases": [{"args": [], "expected": 1}]}
    )
    assert "SyntaxError" in str(syntax_res["error"])


def _all_coding_problem_files() -> list[Path]:
    return sorted(p for p in CODING_KB_DIR.glob("*.md") if p.name != "INDEX.md")


@pytest.mark.parametrize(
    "problem_md",
    _all_coding_problem_files(),
    ids=lambda p: p.stem,
)
def test_knowledge_base_reference_solutions_pass(problem_md: Path, tmp_path: Path) -> None:
    code = _extract_reference_solution(problem_md)
    sol_path = tmp_path / f"{problem_md.stem}.py"
    sol_path.write_text(code, encoding="utf-8")

    result = run_solution(sol_path, problem_md, timeout=10.0)
    assert result.error is None, f"{problem_md.name} errored: {result.error}"
    assert result.total > 0
    assert result.all_passed, f"{problem_md.name} failed: {result.to_dict()}"


def test_unordered_numbers_match_like_ordered_numbers(tmp_path: Path) -> None:
    solution = _write_solution(tmp_path, "def solve():\n    return [2, 1.0]\n")
    cases = _write_cases(
        tmp_path,
        {"function": "solve", "unordered": True, "cases": [{"args": [], "expected": [1, 2]}]},
    )
    assert run_solution(solution, cases).all_passed


def test_huge_integer_result_is_a_wrong_answer_not_a_crash(tmp_path: Path) -> None:
    solution = _write_solution(tmp_path, "def solve():\n    return 10**5000\n")
    cases = _write_cases(tmp_path, {"function": "solve", "cases": [{"args": [], "expected": 1}]})
    result = run_solution(solution, cases)
    assert result.error is None
    assert result.passed == 0
    assert "integer with" in str(result.cases[0].actual)
