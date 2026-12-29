# Low-level design

Python 3.15. Runtime uses the standard library only.

## Layers
```
cli  ->  services  ->  domain
 |          |
 |          v
 +----->  ports  <-  adapters
```
`domain` imports nothing from other layers. `services` depend on `ports`, never on adapters. `cli` is the only place that wires adapters together.

## Domain (`coach/domain`)
### `models.py`
Enums (`StrEnum`):
- `Track`: `sde`, `ai-ml`, `behavioral`, `gre`, `english`, `custom`
- `ErrorType`: `concept-gap`, `missed-edge-case`, `weak-tradeoff`, `logic-error`, `unclear-communication`
- `Status`: `open`, `closed`

Frozen, slotted, keyword-only dataclasses:
- `Gap(track, topic, subtopic, error_type, severity, detail)`: a mistake just observed.
- `WeakSpot(id, track, topic, subtopic, error_type, severity, detail, occurrences, streak, status, next_review, created_on, updated_on)`: `id` is `int`, dates are `datetime.date`, `next_review` is `None` when closed.
- `Review(weak_spot_id, passed)`
- `QuestionResult(question, answer_summary, worked, missed, model_answer, score)`: `worked` and `missed` are `tuple[str, ...]`; score 1 to 5.
- `Phrasing(said, stronger)`
- `Report(track, topic, verdict, overall_score, summary, questions, phrasing, study_notes, next_drills, gaps, reviews)`: collections are tuples; `overall_score` 1 to 5; `next_drills` has exactly 3 items; at least one question.

Constructors validate in `__post_init__` and raise `ValidationError(field, message)`. Text is trimmed; required text cannot be blank. `subtopic` may be blank. Severity is 1 to 5. `bool` is not accepted as an integer.

### `errors.py`
`CoachError` is the base. Subclasses: `ValidationError`, `NotFoundError`, `StorageError`, `RunnerError`.

### `scheduler.py` (pure functions)
| Function | Rule |
|---|---|
| `open_new(gap, id, today)` | Streak 0, occurrences 1, due in 1 day |
| `record_repeat(spot, gap, today)` | Occurrences +1, streak 0, status open, due in 1 day, severity is the higher value, latest detail and error type |
| `apply_review(spot, passed, today)` | See below |

Review rules:
- Fail, any time: streak 0, status open, due in 1 day.
- Pass when due (`next_review <= today`): streak 1 is due in 3 days; streak 2 in 14 days; streak 3 closes it and clears `next_review`.
- Pass before it is due, or when closed: returned unchanged. Repeating a pass on one day cannot skip the schedule.

## Ports (`coach/ports.py`)
`Protocol` classes:
- `Clock.today() -> date`
- `WeakSpotRepository`: `get(id)`, `find(track, topic, subtopic)`, `add(gap, today) -> WeakSpot`, `update(spot)`, `list_open()`, `list_due(today, track, limit)`, `counts()`
- `ReportStore`: `find_by_digest(digest) -> str | None`, `add(digest, path, report, today)`
- `UnitOfWork`: context manager exposing `weak_spots` and `reports`; commits on success, rolls back on any exception.
- `ReportWriter`: `write(report, today, digest) -> Path`, `discard(path)`
- `WeakSpotWriter`: `write(spots)`

## Services (`coach/services`)
- `WeakSpotService`: `record(gap)`, `review(review)`, `due(track, limit)`, `stats()`.
- `ReportService.save(report) -> SavedReport(path, created, updated_spots)`:
  1. The digest is the SHA-256 of the canonical JSON plus today's date. If it already exists, return the earlier path with `created=False`.
  2. In one unit of work: apply reviews first, then gaps, write the file, store the digest.
  3. If anything fails, roll back and discard the file.
  4. A gap for a spot reviewed as passed in the same report is rejected as contradictory. A gap for one reviewed as failed counts once: `record_repeat` replaces the plain failure.
- `BriefService.build(track, limit)`: due spots, counts, whether `materials/profile.md` exists, and names of files in `materials/`.

After each committed change the weak-spot Markdown is regenerated. If that write fails, the command still succeeds and warns on stderr, because the database is already correct.

## Adapters (`coach/adapters`)
### `sqlite.py`
- `PRAGMA user_version` holds the schema version (1). A newer version raises `StorageError`.
- `PRAGMA foreign_keys=ON`, `busy_timeout=5000`.
- `weak_spots` has `UNIQUE(track, topic_key, subtopic_key)`. Keys are case-folded with whitespace collapsed; original text is kept for display.
- `CHECK` constraints mirror the domain limits. All SQL uses parameters.
- `list_due` order: severity descending, then `next_review`, then id.
- `sqlite3.Error` becomes `StorageError`. A damaged file is never deleted or replaced.

### `markdown.py`
- Report name: `YYYY-MM-DD_<track>_<topic-slug>_<first 8 of digest>.md`.
- Slugs keep ASCII letters, digits and hyphens, at most 50 characters, with `session` as the fallback. No input can choose another folder.
- Files are written to a temporary file in the same folder, then renamed.
- Table cells escape `|` and newlines.

### `runner.py` and `_solution_worker.py`
- `run_solution(solution, cases, timeout)` starts `sys.executable -I _solution_worker.py` in its own process group, with a whole-run time limit (default 10 seconds). On timeout it kills the group.
- `cases` is either a `.json` file or a knowledge-base `.md` file, whose `## Test cases` section holds a JSON block: `{"function", "unordered", "cases": [{"args", "expected"}]}`.
- Every case calls one top-level function. Class problems use a wrapper function, as in `lru-cache.md`.
- The worker sends its result through a dedicated pipe or file, so the solution's own `print` cannot corrupt it. Printed output is limited in size.
- Tuples equal lists. `unordered` ignores top-level order only.
- This is a time limit, not a security sandbox. Run only your own code.

## CLI (`coach/cli.py`)
| Command | Purpose |
|---|---|
| `coach brief [--track T] [--limit N]` | Everything needed to start a session |
| `coach report FILE` | Validate and save a JSON draft; `-` reads stdin |
| `coach due [--track T] [--limit N]` | Due weak spots |
| `coach add --track --topic [--subtopic] --error-type --severity --detail` | Log one weak spot |
| `coach pass ID`, `coach fail ID` | Record a review |
| `coach stats` | Counts by track and status |
| `coach run SOLUTION CASES [--timeout S]` | Test code |

- Success prints one JSON object to stdout and exits 0.
- Failure prints `{"error": {"type", "message", "field"?}}` to stderr. Exit codes: 2 invalid input, 3 not found, 4 storage, 5 runner.
- `coach run` exits 0 when all cases pass and 1 when any fail.
- The project folder is `COACH_HOME` if set, otherwise the nearest parent folder with a `pyproject.toml` naming `coach`.
- Draft JSON uses the dataclass field names. Unknown and missing fields are rejected with the field path, such as `gaps[0].severity`.

## Tests
- Unit: domain, scheduler and services with in-memory fakes and a fixed clock.
- Integration: SQLite, Markdown, runner and CLI in temporary folders.
- At least 90% coverage; `mypy --strict` and `ruff` clean.
