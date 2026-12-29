# Step 1: core logic

You are implementing part of this project. First read docs/HLD.md, docs/LLD.md and pyproject.toml; they are the specification. Follow them exactly and do not edit them. Edit only the files your task lists. Do not commit, install packages, use the network, or touch anything outside this folder.
Standards: Python 3.15 idioms, full type hints, small functions, concise docstrings on public APIs (explain why, not the obvious), no dead code, no TODOs, no blanket excepts, no `# type: ignore` or `# noqa` unless truly unavoidable with a reason.
Run tools directly from .venv/bin (for example `.venv/bin/ruff check src tests`, `.venv/bin/ruff format`, `.venv/bin/mypy`, `.venv/bin/pytest`), limited to your own files. Finish only when they pass. If the specification is ambiguous or wrong, choose the simplest reading and say so in your final message. End with a short list of files written and check results.

TASK:
Core. Write src/coach/domain/errors.py, src/coach/domain/models.py, src/coach/domain/scheduler.py, src/coach/ports.py, src/coach/services/weak_spots.py, src/coach/services/reports.py, src/coach/services/brief.py, and tests/unit/ (including tests/unit/fakes.py with in-memory fakes and a fixed clock whose unit of work really rolls back). Services receive every dependency through their constructors. Cover all review rules, early pass, fail after two passes, reopening a closed spot, contradictory report, passed/failed review combined with a gap, duplicate report, and rollback on writer failure. Do not write adapters or the CLI.
