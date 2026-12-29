# Relentless Interviewer

A voice-first AI interviewer that runs in the Antigravity CLI (`agy`), interviews you on any subject, tracks your weak spots, and brings them back until you fix them.

## Quick start

1. Make sure [`uv`](https://docs.astral.sh/uv/getting-started/installation/) and `agy` are installed.
2. Start a session from this folder:
   ```bash
   ./start.sh
   ```
   This syncs the local environment, opens the local camera and timer page (`room/index.html`, connected to nothing), and launches `agy`. Use `./start.sh --no-camera` to skip the camera page.
3. Press **F6** in `agy` to speak (or type your answers, or use `/voice dictate`).
4. Try saying:
   - `"Start a strict SDE interview"`
   - `"Interview me on my resume"`
   - `"Run an AI system design interview"`
   - `"Mock behavioral round"`
   - `"Drill my weak spots"`
   - `"End interview"` when you are ready for your scored debrief.

## Personal materials (`materials/`)

Drop files you want to be interviewed on into `materials/` (kept private and ignored by Git):
- `materials/profile.md` — your target role, level, companies, and focus areas.
- Resumes, notes, PDFs, or job descriptions you want questions pulled from.

## How weak spots come back

Every gap found during an interview is saved in `data/coach.db` and mirrored to `data/weak_spots.md` for reading:
- New or missed weak spot: due again in **1 day**.
- Pass 1 when due: due in **3 days**.
- Pass 2 when due: due in **14 days**.
- Pass 3 when due: marked **closed** (reopens automatically if the mistake returns).
- Passing before the due date does not skip ahead.

## Where reports live

After each debrief, a full Markdown report is saved in `reports/` (named `YYYY-MM-DD_<track>_<topic>_<id>.md`) with scores, evidence, question-by-question model answers, stronger phrasing, and three next drills.

## Limits to keep in mind

- **Antigravity quota:** if your quota resets mid-interview, continue the same conversation afterward and end it normally.
- **Privacy:** files stay on your computer, but voice audio and any file the agent reads are sent to Google through Antigravity.
- **Speech metrics:** filler-word and pacing notes are approximate impressions from transcripts, not acoustic measurements.
- **Code runner:** `coach run` enforces a time limit, not a security sandbox — run only your own code.

## Common fixes

- **`uv` or `agy` not found:** install the missing tool and ensure it is on your `PATH`.
- **Voice not working:** type your answers directly, or run `/voice dictate`.
- **Camera page did not open:** open `room/index.html` manually in your browser, or run `./start.sh --no-camera`.
- **Database error:** `coach` never deletes or overwrites a damaged `data/coach.db`; inspect or restore your backup before retrying.

## Developer checks

Runtime uses Python 3.15 and the standard library only. Design specs live in [docs/HLD.md](docs/HLD.md) and [docs/LLD.md](docs/LLD.md); content licenses are in [knowledge_base/SOURCES.md](knowledge_base/SOURCES.md).

```bash
.venv/bin/ruff check src tests
.venv/bin/ruff format --check src tests
.venv/bin/mypy
.venv/bin/pytest --cov=coach
```
