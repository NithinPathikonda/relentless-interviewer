# Relentless Interviewer

A voice-first AI interviewer that runs in the Antigravity CLI (`agy`), interviews you on any subject, tracks your weak spots, and brings them back until you fix them.

## Quick start

1. Make sure [`uv`](https://docs.astral.sh/uv/getting-started/installation/) and `agy` are installed.
2. Start a session from this folder:
   ```bash
   ./start.sh
   ```
   This opens the interview room at `http://127.0.0.1:8765/`. Use Chrome, and allow the microphone and camera when asked.
3. Choose **My repository** and paste a GitHub link or the full path of a project folder, or pick another interview. Then select **Start interview**. The first question takes about a minute, because the interviewer reads its guide and your code first. Later replies take about 5 to 10 seconds.
4. Listen to the question, then talk. The microphone opens by itself and stays open while you think. Select **Send answer** when you finish.
5. Select **End interview** for your scored debrief.

Choose a **Mode** before you start. **Interview** behaves like a real interviewer and gives feedback only at the end; if an answer is wrong, it asks a follow-up on the same point before moving on. **Learn** says after each answer whether you were right and why. The weak-spot drill always corrects you.

You can type at any time. To use Antigravity in the terminal instead, run `./start.sh --terminal`.

## Human voice (optional, Apple Silicon)

A natural-sounding interviewer that runs on your Mac, with Qwen3-TTS.

1. Install it once (about 3 GB): `./start.sh --setup-voice`
2. Run `./start.sh` and switch **Human voice** on at the top of the page.
3. Pick **Aiden** or **Ryan**, a speaking style and a speed, then select **Test voice**.

While it is on it holds about 3 to 4 GB of memory. It frees that after the debrief, after 10 minutes of silence, when you switch it off, and when the room closes. The browser voice is used whenever it is not ready. Closing only the browser tab does not close the room; press **Ctrl+C** in the terminal.

Choose **Your accent** beside the voice so Chrome recognises your speech better.

## Personal materials (`materials/`)

Drop files you want to be interviewed on into `materials/` (kept private and ignored by Git):
- `materials/profile.md` — your target role, level, companies, and focus areas.
- Resumes, notes, PDFs, or job descriptions you want questions pulled from.

## Model and usage

The row under the camera shows the tokens this interview has used, and how much of your 5-hour and weekly limits is left. Choose another model there at any time; the interview continues. The default is **Gemini Helium (Low)**, the fastest in our test. **Low** models reply fastest. Gemini models share one limit, and Claude models have a separate one.

## Interviews on your repositories

The interviewer reads your code, asks why it works the way it does, and checks your answers against the real files. Weak spots are tracked per repository, so the next session starts where you struggled.

- It works on a private copy in `materials/repos/`, taken from your latest commit. Your project is never changed.
- Commit your work first, because uncommitted changes are not included.
- Code it reads is sent to Google through Antigravity. Do not use a repository you are not allowed to share.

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
- **Privacy:** video never leaves your browser, and the human voice runs on your Mac. Chrome sends your speech to Google to turn it into text, and your answers and any file the agent reads go to Google through Antigravity.
- **Speech metrics:** filler-word and pacing notes are approximate impressions from transcripts, not acoustic measurements.
- **Code runner:** `coach run` enforces a time limit, not a security sandbox — run only your own code.

## Common fixes

- **`uv` or `agy` not found:** install the missing tool and ensure it is on your `PATH`.
- **Microphone not working:** use Chrome, allow the microphone from the icon beside the address bar, and turn Chrome on in System Settings > Privacy & Security > Microphone. You can always type.
- **"The room may already be running":** close the other terminal, or run `./start.sh --port 9000`.
- **Human voice says Failed:** see `data/voice.log`, then switch it off and on.
- **Database error:** `coach` never deletes or overwrites a damaged `data/coach.db`; inspect or restore your backup before retrying.

## Developer checks

Runtime uses Python 3.15 and the standard library only. Design specs live in [docs/HLD.md](docs/HLD.md) and [docs/LLD.md](docs/LLD.md); content licenses are in [knowledge_base/SOURCES.md](knowledge_base/SOURCES.md).

```bash
.venv/bin/ruff check src tests
.venv/bin/ruff format --check src tests
.venv/bin/mypy
.venv/bin/pytest --cov=coach
```
