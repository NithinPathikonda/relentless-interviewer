"""Isolated subprocess worker that imports and tests a candidate solution."""

import copy
import importlib.machinery
import io
import json
import math
import sys
import types
from collections import Counter
from pathlib import Path
from types import CodeType

MAX_CAPTURED_OUTPUT_CHARS = 65_536
MAX_REPR_CHARS = 500
MAX_JSON_DEPTH = 32
MAX_JSON_INT_BITS = 10_000


class _CappedStream(io.TextIOBase):
    """Text sink that accepts writes without growing unboundedly."""

    def __init__(self, limit: int = MAX_CAPTURED_OUTPUT_CHARS) -> None:
        self._limit = limit
        self._written = 0

    def write(self, s: str) -> int:
        if self._written < self._limit:
            self._written += min(len(s), self._limit - self._written)
        return len(s)

    def flush(self) -> None:
        return None


def _canonical_seq_key(seq: list[object] | tuple[object, ...], depth: int) -> object | None:
    items: list[object] = []
    for elem in seq:
        key = _canonical_key(elem, depth + 1)
        if key is None:
            return None
        items.append(key)
    return ("seq", tuple(items))


def _canonical_dict_key(mapping: dict[object, object], depth: int) -> object | None:
    pairs: list[tuple[str, object]] = []
    for k, v in mapping.items():
        if not isinstance(k, str):
            return None
        key = _canonical_key(v, depth + 1)
        if key is None:
            return None
        pairs.append((k, key))
    pairs.sort(key=lambda pair: pair[0])
    return ("dict", tuple(pairs))


def _canonical_key(value: object, depth: int = 0) -> object | None:
    if depth > MAX_JSON_DEPTH:
        return None
    result: object | None = None
    if value is None:
        result = ("none",)
    elif isinstance(value, bool):
        result = ("bool", value)
    elif isinstance(value, int):
        result = ("number", value)
    elif isinstance(value, float):
        result = ("number", value) if math.isfinite(value) else None
    elif isinstance(value, str):
        result = ("str", value)
    elif isinstance(value, (list, tuple)):
        result = _canonical_seq_key(value, depth)
    elif isinstance(value, dict):
        result = _canonical_dict_key(value, depth)
    return result


def _sequences_equal(
    actual: list[object] | tuple[object, ...],
    expected: list[object] | tuple[object, ...],
) -> bool:
    return len(actual) == len(expected) and all(
        _values_equal(a, e) for a, e in zip(actual, expected, strict=True)
    )


def _dicts_equal(actual: dict[object, object], expected: dict[object, object]) -> bool:
    return actual.keys() == expected.keys() and all(
        _values_equal(actual[k], expected[k]) for k in expected
    )


def _values_equal(actual: object, expected: object) -> bool:
    if isinstance(actual, bool) != isinstance(expected, bool):
        return False
    if isinstance(actual, (list, tuple)) or isinstance(expected, (list, tuple)):
        return (
            isinstance(actual, (list, tuple))
            and isinstance(expected, (list, tuple))
            and _sequences_equal(actual, expected)
        )
    if isinstance(actual, dict) or isinstance(expected, dict):
        return (
            isinstance(actual, dict)
            and isinstance(expected, dict)
            and _dicts_equal(actual, expected)
        )
    try:
        return bool(actual == expected)
    except TypeError, ValueError:
        return False


def _matches_expected(actual: object, expected: object, *, unordered: bool) -> bool:
    if not unordered:
        return _values_equal(actual, expected)
    if not isinstance(actual, (list, tuple)) or not isinstance(expected, (list, tuple)):
        return _values_equal(actual, expected)
    if len(actual) != len(expected):
        return False

    actual_keys = [_canonical_key(item) for item in actual]
    expected_keys = [_canonical_key(item) for item in expected]
    if all(k is not None for k in actual_keys) and all(k is not None for k in expected_keys):
        return Counter(actual_keys) == Counter(expected_keys)

    used = [False] * len(expected)
    for item in actual:
        matched = False
        for idx, exp_item in enumerate(expected):
            if not used[idx] and _values_equal(item, exp_item):
                used[idx] = True
                matched = True
                break
        if not matched:
            return False
    return True


def _safe_repr(value: object) -> str:
    try:
        text = repr(value)
    except Exception as exc:
        return f"<unprintable {type(value).__name__}: {exc}>"
    if len(text) > MAX_REPR_CHARS:
        return f"{text[:MAX_REPR_CHARS]}..."
    return text


def _container_to_json_safe(
    value: list[object] | tuple[object, ...] | dict[object, object],
    visited: set[int],
    depth: int,
) -> object:
    obj_id = id(value)
    if obj_id in visited:
        return "<circular>"
    visited.add(obj_id)
    try:
        if isinstance(value, (list, tuple)):
            return [_to_json_safe(item, visited, depth + 1) for item in value]
        if not all(isinstance(k, str) for k in value):
            return _safe_repr(value)
        return {str(k): _to_json_safe(v, visited, depth + 1) for k, v in value.items()}
    finally:
        visited.remove(obj_id)


def _to_json_safe(value: object, seen: set[int] | None = None, depth: int = 0) -> object:
    if isinstance(value, int) and value.bit_length() > MAX_JSON_INT_BITS:
        return f"<integer with {value.bit_length()} bits>"
    if value is None or isinstance(value, (bool, int, str)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else _safe_repr(value)
    if depth >= MAX_JSON_DEPTH:
        return _safe_repr(value)
    if isinstance(value, (list, tuple, dict)):
        visited = set() if seen is None else seen
        return _container_to_json_safe(value, visited, depth)
    return _safe_repr(value)


def _write_result(result_path: Path, payload: dict[str, object]) -> None:
    text = json.dumps(payload, ensure_ascii=False)
    result_path.write_text(text, encoding="utf-8")


class _NoBytecodeLoader(importlib.machinery.SourceFileLoader):
    """Loads candidate source directly so stale .pyc files are never reused."""

    def get_code(self, fullname: str) -> CodeType:
        source_path = self.get_filename(fullname)
        source_bytes = self.get_data(source_path)
        return self.source_to_code(source_bytes, source_path)


def _execute_suite(
    solution_path: Path,
    spec: dict[str, object],
) -> dict[str, object]:
    func_name = str(spec["function"])
    unordered = bool(spec["unordered"])
    raw_cases = spec["cases"]
    if not isinstance(raw_cases, list):
        return {"passed": 0, "total": 0, "cases": [], "error": "Invalid cases payload"}
    total = len(raw_cases)

    try:
        loader = _NoBytecodeLoader("candidate_solution", str(solution_path))
        module = types.ModuleType("candidate_solution")
        module.__file__ = str(solution_path)
        loader.exec_module(module)
    except (Exception, SystemExit) as exc:
        return {
            "passed": 0,
            "total": total,
            "cases": [],
            "error": f"{type(exc).__name__}: {exc}",
        }

    target = getattr(module, func_name, None)
    if not callable(target):
        return {
            "passed": 0,
            "total": total,
            "cases": [],
            "error": f"Function '{func_name}' not found in solution",
        }

    results: list[dict[str, object]] = []
    passed_count = 0
    for idx, case in enumerate(raw_cases):
        args = copy.deepcopy(case["args"])
        expected = case["expected"]
        try:
            actual = target(*args)
        except (Exception, SystemExit) as exc:
            results.append(
                {
                    "index": idx,
                    "passed": False,
                    "expected": _to_json_safe(expected),
                    "actual": None,
                    "error": f"{type(exc).__name__}: {exc}",
                }
            )
            continue

        ok = _matches_expected(actual, expected, unordered=unordered)
        if ok:
            passed_count += 1
        results.append(
            {
                "index": idx,
                "passed": ok,
                "expected": _to_json_safe(expected),
                "actual": _to_json_safe(actual),
                "error": None,
            }
        )

    return {
        "passed": passed_count,
        "total": total,
        "cases": results,
        "error": None,
    }


def main(argv: list[str]) -> int:
    """Run candidate solution against JSON test spec and write JSON result file."""
    expected_args = 4
    if len(argv) != expected_args:
        return 2

    solution_path = Path(argv[1])
    spec_path = Path(argv[2])
    result_path = Path(argv[3])

    spec = json.loads(spec_path.read_text(encoding="utf-8"))

    # Redirect Python-level stdout/stderr to capped sinks so noisy prints stay bounded.
    sys.stdout = _CappedStream()
    sys.stderr = _CappedStream()

    payload = _execute_suite(solution_path, spec)
    _write_result(result_path, payload)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
