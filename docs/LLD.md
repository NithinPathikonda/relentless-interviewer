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
- `QuestionResult(question, answer_summary, worked, missed, model_answer, score, confidence)`: `worked` and `missed` are `tuple[str, ...]`; score 1 to 5; `confidence` is 1 to 5, or `None` when not asked.
- `DimensionScore(name, score, evidence)`: one scoring area, 1 to 5, with a required quote or fact.
- `ReportSummary(track, topic, level, overall_score, questions, created_on)`: a past session, for planning the next one.
- `Phrasing(said, stronger)`
- `Report(track, topic, level, verdict, overall_score, dimensions, summary, questions, phrasing, study_notes, next_drills, gaps, reviews)`: collections are tuples; `level` and `overall_score` 1 to 5; 3 to 6 `dimensions` with unique names; `next_drills` has exactly 3 items; at least one question.

Constructors validate in `__post_init__` and raise `ValidationError(field, message)`. Text is trimmed; required text cannot be blank. `subtopic` may be blank. Severity is 1 to 5. `bool` is not accepted as an integer.

### `errors.py`
`CoachError` is the base. Subclasses: `ValidationError`, `NotFoundError`, `StorageError`, `RunnerError`, `AgentError`.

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

### `progress.py` (pure functions)
`suggest_level(recent: Sequence[ReportSummary]) -> int`, newest first:
- No history: 2.
- Otherwise start from the newest session's level and average the scores of the newest two sessions at that level.
- Average 4 or more: one level up. Average 2 or less: one level down. Otherwise unchanged. Always 1 to 5.

## Ports (`coach/ports.py`)
`Protocol` classes:
- `Clock.today() -> date`
- `WeakSpotRepository`: `get(id)`, `find(track, topic, subtopic)`, `add(gap, today) -> WeakSpot`, `update(spot)`, `list_open()`, `list_due(today, track, limit)`, `counts()`
- `ReportStore`: `find_by_digest(digest) -> str | None`, `add(digest, path, report, today)`, `recent(track, limit) -> tuple[ReportSummary, ...]` (newest first)
- `UnitOfWork`: context manager exposing `weak_spots` and `reports`; commits on success, rolls back on any exception.
- `ReportWriter`: `write(report, today, digest) -> Path`, `discard(path)`
- `WeakSpotWriter`: `write(spots)`
- `MaterialsReader`: `has_profile()`, `list_files()`
- `RepoLibrary`: `fetch(source) -> Path`
- `Interviewer`: `model`, `use_model(model)`, `ask(text) -> Reply(text, total_tokens)`, `reset()`
- `ModelAccount`: `models()`, `limits()`

## Services (`coach/services`)
- `WeakSpotService`: `record(gap)`, `review(review)`, `due(track, limit)`, `stats()`. Stats include the last 10 scores and levels per track.
- `ReportService.save(report) -> SavedReport(path, created, updated_spots)`:
  1. The digest is the SHA-256 of the canonical JSON plus today's date. If it already exists, return the earlier path with `created=False`.
  2. In one unit of work: apply reviews first, then gaps, write the file, store the digest.
  3. If anything fails, roll back and discard the file.
  4. A gap for a spot reviewed as passed in the same report is rejected as contradictory. A gap for one reviewed as failed counts once: `record_repeat` replaces the plain failure.
- `BriefService.build(track, limit)`: due spots (default limit 3), counts, `suggested_level`, up to 20 distinct `recent_questions` from the last 5 reports, whether `materials/profile.md` exists, and names of files in `materials/`. Level and questions use the given track only; without a track, the level is `null`.

After each committed change the weak-spot Markdown is regenerated. If that write fails, the command still succeeds and warns on stderr, because the database is already correct.

## Adapters (`coach/adapters`)
### `sqlite.py`
- `PRAGMA user_version` holds the schema version (1). A newer version raises `StorageError`.
- `PRAGMA foreign_keys=ON`, `busy_timeout=5000`.
- `weak_spots` has `UNIQUE(track, topic_key, subtopic_key)`. Keys are case-folded with whitespace collapsed; original text is kept for display.
- `reports` stores digest, path, track, topic, level, overall score, questions (JSON array) and date.
- Indexes: `weak_spots(status, next_review)` and `reports(track, created_on)`.
- Each command opens one connection and uses set-based queries, never one query per row.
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

### `agy.py`
- `AgyInterviewer` keeps one `agy --input-format stream-json --output-format stream-json --mode auto --sandbox --model ID` process open. The default model is `gemini-helium-low`. Starting a process takes about 5 seconds, so it is started early and reused. In one side-by-side test, short follow-ups took 2.5 to 3 seconds with Helium Low, 3 to 4.5 with Hydrogen Low, 4.5 to 6 with Carbon Low and 5 to 18.5 with Neon Low.
- Each turn writes one `{"event": "user", "message": {...}}` line and reads until the `result` event. Other events are ignored.
- One turn at a time. A turn over 5 minutes ends the process group.
- `use_model` restarts the process with the new model and the same conversation.
- `agy` reports a running token total for the whole conversation, including turns before a restart. Cached tokens are not included. The first turn after a model change costs more, because the new model reads the conversation again.
- `AgyAccount` reads `agy models` and `agy usage --json`. Neither uses tokens; each takes about 6 seconds, so the page loads them in the background.
- If the process has stopped, the next turn starts a new one with `--conversation ID`.

### `repos.py`
- `GitRepoLibrary.fetch` copies an `https://` link or a local Git folder into `materials/repos/<name>`, which Git ignores. It takes the default branch with the last 50 commits, so uncommitted changes are not included.
- The copy is made beside the target and swapped in only when complete. An existing copy is replaced; the original is never touched.
- `git` runs without a shell or password prompt and stops after 3 minutes. Private repositories work when `git` is already signed in.
- Sessions use the `custom` track with the repository name as the topic, so no schema change is needed.

### `voice.py` and `voice/`
- `voice/` is its own `uv` project (Python 3.12, `mlx-audio`, locked). `voice/model.json` pins the model and revision.
- `voice/worker.py` reads one JSON request per line on stdin and writes `ready`, `audio` (base64 16-bit mono PCM, 24 kHz), `done` and `error` events. `{"cancel": id}` stops a request. It exits when stdin closes, even while loading or generating.
- `QwenSpeaker` runs the worker in its own process group with `HF_HUB_OFFLINE=1`. States: `off`, `loading`, `ready`, `speaking`, `sleeping`, `failed`, `not_installed`. The switch is saved in `data/voice.json`; worker messages go to `data/voice.log`.
- Limits: load 180 s, silence between audio pieces 30 s, idle 10 minutes. Stopping closes stdin, waits 3 s, then kills the group.
- Voices: Aiden, Ryan. Styles: `natural`, `friendly`, `strict`. Paces: `slower`, `normal`, `faster`, added to the style instruction so that pitch does not change. Text is limited to 2,000 characters, and output length is capped by word count.
- Measured on an Apple M5 with 16 GB: 0.17 s to first audio once loaded, generation about twice as fast as playback, 3.1 GB when ready and 3.8 GB while speaking, about 4 to 7 s to load.

## Room (`coach/room.py` and `room/`)
- `RoomServer` listens on `127.0.0.1` only, port 8765 by default. The port is fixed so the browser remembers the microphone permission.
- `GET /`, `/room.css`, `/room.js` and `/icon.svg` are the only files served. The page receives a random token for each run.
- `POST /api/message` with `{"text"}` returns `{"reply"}`. `POST /api/repo` with `{"text"}` copies a repository and returns its `{"name"}`. `POST /api/reset` starts a new conversation. Errors return `{"error"}`.
- `GET /api/models` and `GET /api/limits` need the token too. `POST /api/model` with `{"text": ID}` changes the model. Limits are refreshed after a reply, at most once a minute.
- `GET /api/voice` returns `{"enabled", "state", "memory_gb", "reason"}`. `POST /api/voice` with `{"enabled"}` is the switch; `POST /api/voice/wake` and `/api/voice/sleep` load and free it.
- `POST /api/speech` with `{"text", "voice", "style", "pace"}` streams audio as pieces, each prefixed with a 4-byte big-endian length; an empty piece means complete. It returns 503 when the voice is not ready.
- The page asks for one sentence at a time, plays pieces with Web Audio as they arrive, and uses the browser voice from the first sentence that fails. It checks `/api/voice` every 2 seconds.
- Every request needs the exact `Host`. Every `POST` also needs the token header and, when present, the matching `Origin`. Bodies are limited to 64 KB.
- Page states: setup, thinking, speaking, listening, ready. The microphone opens after each spoken question and stays open through pauses until the answer is sent.
- The first message of a session starts with the chosen mode, Interview or Learn, above any user requirements. The weak-spot drill has no mode, because it always teaches.
- Fenced blocks in a reply are shown but not spoken. If a turn fails, the answer returns to the text box.

## CLI (`coach/cli.py`)
| Command | Purpose |
|---|---|
| `coach brief [--track T] [--limit N]` | Everything needed to start a session |
| `coach report FILE` | Validate and save a JSON draft; `-` reads stdin |
| `coach due [--track T] [--limit N]` | Due weak spots |
| `coach add --track --topic [--subtopic] --error-type --severity --detail` | Log one weak spot |
| `coach pass ID`, `coach fail ID` | Record a review |
| `coach stats` | Counts by track and status |
| `coach repo SOURCE` | Copy a repository to be interviewed on |
| `coach room [--port P] [--no-open]` | Open the voice interview page until Ctrl+C |
| `coach run SOLUTION CASES [--timeout S]` | Test code |

- Except for `coach room`, success prints one JSON object to stdout and exits 0.
- Failure prints `{"error": {"type", "message", "field"?}}` to stderr. Exit codes: 2 invalid input, 3 not found, 4 storage, 5 runner, 6 interviewer or room.
- `coach run` exits 0 when all cases pass and 1 when any fail.
- The project folder is `COACH_HOME` if set, otherwise the nearest parent folder with a `pyproject.toml` naming `coach`.
- Draft JSON uses the dataclass field names. Unknown and missing fields are rejected with the field path, such as `gaps[0].severity`.

## Tests
- Unit: domain, scheduler and services with in-memory fakes and a fixed clock.
- Integration: SQLite, Markdown, runner and CLI in temporary folders. The room is tested with a fake `agy`. The voice tests run the real worker with stand-in libraries, so they need no model.
- Speed: `coach brief` with 1,000 weak spots and 200 reports finishes in under 300 ms, measured as the best of five runs.
- At least 90% coverage; `mypy --strict` and `ruff` clean.
