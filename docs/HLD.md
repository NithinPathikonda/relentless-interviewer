# High-level design

## Goal
A voice interviewer that runs in the Antigravity CLI (`agy`), interviews on any subject, finds weak spots and brings them back until they are fixed. It costs nothing beyond the existing Antigravity plan.

**Not goals:** cheating checks, AI video, a hosted service, multiple users.

## Components
```mermaid
flowchart LR
    U([You]) <-->|voice or text| A[agy CLI]
    A -->|follows| R[AGENTS.md and skills]
    A -->|reads| M[materials, knowledge_base, workspace]
    A -->|runs| C[coach CLI]
    C --> D[(data/coach.db)]
    C --> P[reports/*.md]
    C --> W[data/weak_spots.md]
    U --- B[room/index.html: camera and timer]
```

| Component | Responsibility |
|---|---|
| `agy` | Speech, questions, follow-ups, judging answers, teaching |
| Skills | How to interview and train, per subject |
| `coach` | Review dates, streaks, validation, storage, running code |
| Room page | Shows your own camera and a timer; connected to nothing |

## Main decisions
1. **The model judges; code does the bookkeeping.** Models are unreliable at dates and counts, so tested Python owns them.
2. **Two calls per session.** `coach brief` at the start and `coach report` at the end. Fewer tool calls means fewer pauses in a voice conversation.
3. **SQLite is the source of truth.** Markdown files are generated for reading and never read back.
4. **Standard library only at runtime.** Nothing to update or break.
5. **Saving a report is one operation.** The report and its weak spots are stored together. Sending the same report again changes nothing.

## What makes it a better interviewer
| Feature | How it works | Owner |
|---|---|---|
| Adaptive difficulty | Starts at a level from 1 to 5 based on recent scores, then moves up or down during the session | `coach` suggests, `agy` adjusts |
| No repeated questions | Recent questions are supplied at the start and avoided | `coach` |
| Deeper follow-ups | Clarify, justify, edge case, scale or change, failure. It stops where the answer breaks | Skills |
| Scores you can compare | Each track has fixed scoring areas, and every score needs a quote or fact as evidence | Skills and `coach` |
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
    participant A as agy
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
Files stay on this computer and personal folders are ignored by Git. Voice, and any file the agent reads, goes to Google through Antigravity.

## Failure handling
| Failure | Behaviour |
|---|---|
| Quota runs out mid-interview | Continue the conversation after the reset, then end it normally |
| Invalid report draft | `coach` names the bad field; the agent fixes it and retries; nothing is saved |
| Damaged database | Clear error; the file is never overwritten |
| Voice unavailable | Type, or use `/voice dictate` |
| Solution never finishes | Process is killed at the time limit |
