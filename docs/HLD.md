# High-level design

## Goal
A voice interviewer that runs in the Antigravity CLI (`agy`), interviews mainly on the user's own repositories, or on any other subject, finds weak spots and brings them back until they are fixed. It costs nothing beyond the existing Antigravity plan.

**Not goals:** cheating checks, AI video, a hosted service, multiple users.

## Components
```mermaid
flowchart LR
    U([You]) <-->|voice or text| B[room page in Chrome]
    B <-->|text| S[coach room: local server]
    S <-->|text in, audio out| V[voice worker: Qwen3-TTS, optional]
    S <-->|one conversation| A[agy CLI]
    A -->|follows| R[AGENTS.md and skills]
    A -->|reads| M[materials, knowledge_base, workspace]
    A -->|runs| C[coach CLI]
    C --> D[(data/coach.db)]
    C --> P[reports/*.md]
    C --> W[data/weak_spots.md]
```

| Component | Responsibility |
|---|---|
| `agy` | Questions, follow-ups, judging answers, teaching |
| Skills | How to interview and train, per subject |
| `coach` | Review dates, streaks, validation, storage, running code |
| Room page | Microphone, spoken questions, transcript, camera and timer. The browser turns speech into text, and reads replies aloud when the human voice is off |
| `coach room` | Serves the page on this computer only, passes messages to `agy` and runs the voice worker |
| Voice worker | Turns reply text into natural speech on this Mac. A separate Python environment, so the app keeps no runtime packages |

## Main decisions
1. **The model judges; code does the bookkeeping.** Models are unreliable at dates and counts, so tested Python owns them.
2. **Two calls per session.** `coach brief` at the start and `coach report` at the end. Fewer tool calls means fewer pauses in a voice conversation.
3. **SQLite is the source of truth.** Markdown files are generated for reading and never read back.
4. **Standard library only at runtime.** Nothing to update or break. The optional voice has its own locked environment in `voice/`.
5. **The browser listens; speaking can be local.** Speech recognition stays in Chrome. Thinking time is never cut off, because an answer is sent only when you choose to send it. For speaking, Qwen3-TTS on this Mac sounds human and follows a written speaking style, at no cost. It holds about 3 to 4 GB of memory, so it is off by default, loads only when needed and is stopped when idle. The browser voice covers every moment it is not ready.
6. **Only our page may use the server.** `agy` can run commands, so requests need a secret from the page, the right origin and the right host name.
7. **Repositories come first, as private copies.** Questions about your own code show real understanding better than general ones. Working on a copy means an interview can never change the original. The knowledge base adds at most one relevant question per repository session.
8. **Saving a report is one operation.** The report and its weak spots are stored together. Sending the same report again changes nothing.

## Human voice
| Rule | Behaviour |
|---|---|
| Off | No worker process, so no memory or compute |
| Loading | Starting an interview or testing the voice loads it; the browser voice is used meanwhile |
| Sleeping | Stopped after the debrief is spoken, or after 10 minutes without speech |
| Closing | The worker stops with the room, and exits by itself if the room is force-killed |

## Models and limits
The page shows the model, the tokens used by this interview, and what is left of the plan's 5-hour and weekly limits. The user can change model at any time and the conversation continues. The default is a low thinking level, because pauses matter more in speech.

## What makes it a better interviewer
| Feature | How it works | Owner |
|---|---|---|
| Adaptive difficulty | Starts at a level from 1 to 5 based on recent scores, then moves up or down during the session | `coach` suggests, `agy` adjusts |
| No repeated questions | Recent questions are supplied at the start and avoided | `coach` |
| Deeper follow-ups | Clarify, justify, edge case, scale or change, failure. It stops where the answer breaks | Skills |
| Scores you can compare | Each track has fixed scoring areas, and every score needs a quote or fact as evidence | Skills and `coach` |
| Interview or Learn | Interview holds all feedback for the debrief and checks a wrong answer with a follow-up before moving on; Learn says after each answer whether it was right | Room page and skills |
| Confidence check | Sometimes asks how sure you are before moving on. Confident mistakes are treated as more serious | Skills |
| Real understanding | A returning weak spot is tested with a new scenario, not the old wording | Skills |

## Speed
Pauses ruin a spoken interview, so work is kept away from the conversation:
- No tool calls between a question and its follow-up, except to read or run code.
- One track guide and at most two problem files are opened per session.
- `coach brief` returns only what the interviewer needs, in under 300 ms with 1,000 weak spots.

## Session flow
```mermaid
sequenceDiagram
    participant U as You
    participant A as room page and agy
    participant C as coach
    U->>A: Start a strict SDE interview
    A->>C: brief --track sde
    C-->>A: due weak spots, suggested level, recent questions
    loop each question
        A->>U: one question
        U->>A: answer
        A->>U: follow-up
    end
    U->>A: End interview
    A->>C: report (JSON draft)
    C-->>A: report path, next review dates
    A->>U: verdict, top fixes, next drill
```

## Privacy
Files stay on this computer and personal folders are ignored by Git. Video never leaves the browser. The human voice runs on this computer; its model is downloaded once from Hugging Face by `./start.sh --setup-voice`. Chrome sends speech to Google to turn it into text, and answers and any file the agent reads go to Google through Antigravity.

## Failure handling
| Failure | Behaviour |
|---|---|
| Quota runs out mid-interview | Continue the conversation after the reset, then end it normally |
| Invalid report draft | `coach` names the bad field; the agent fixes it and retries; nothing is saved |
| Damaged database | Clear error; the file is never overwritten |
| Human voice loading, slow or crashed | The browser voice speaks instead, and the page says so |
| Room closed while the page is open | The page shows "Server stopped" and stops sound and the microphone |
| Microphone blocked or unavailable | The page explains why; type the answer instead |
| `agy` stops or takes over 5 minutes | The answer stays in the text box; sending it again resumes the same conversation |
| Solution never finishes | Process is killed at the time limit |
