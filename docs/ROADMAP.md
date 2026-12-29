# Roadmap: a harness that improves itself

## Goal
Each session should make you better, and should also give the interviewer evidence for improving itself.

The language model does not change. What improves is the **harness** around it: the skills, track guides, question choice, difficulty rules and review schedule. The improvement becomes recursive in M6, when the harness also improves the way it finds and tests its own changes.

**Status:** M0 is being built. L1, L2 and M1 to M6 are planned, and are not yet part of the [HLD](HLD.md) or [LLD](LLD.md).

## Two paths
- **Learner path (L1, L2):** you improve. The interviewer works on your weakest areas until you show real progress, then moves on.
- **Harness path (M1 to M6):** the interviewer improves, using evidence from the learner path.

## Learner path
M0 already saves weak spots, brings them back on a schedule and adjusts difficulty. It does not yet group them into areas, decide what to work on next, or show progress over time.

| | Milestone | What it adds | Done when |
|---|---|---|---|
| **L1** | Focused coaching | Picks your weakest areas, works on them, and moves on when you improve | One area goes from focus to improved using the rules below, and the next one starts without you asking |
| **L2** | Progress report | `coach progress` writes a detailed report across sessions | Every claim in it links to a saved session, and you agree with its top 3 weak areas |

### How it moves you forward
An area is one topic within a track, such as "caching" in system design.

| Stage | Meaning | Moves on when |
|---|---|---|
| **Focus** | At most 2 areas at a time, chosen by severity, how often the mistake repeats, and how recent it is | You pass its weak spots on 2 separate scheduled reviews, unaided, each in a new scenario |
| **Improved** | The next weakest area takes its place | You pass again 14 days later |
| **Mastered** | Asked only now and then, inside other questions | A later failure returns it to Focus |

- About 60% of a session goes to focus areas, 20% to reviewing improved ones, and 20% to new topics, so unknown weak areas are still found.
- After 3 failed reviews in a row, it stops repeating the question. It teaches the missing basics, then tries an easier one.
- Difficulty rises within an area before the area counts as improved, so passing only easy questions is not enough.
- `coach` applies these rules in tested code. The model asks and judges; it does not decide when you have improved.

### What the detailed report contains
1. **Summary:** what improved, what did not, and the one thing to work on next.
2. **Each area:** stage, first and latest scores, level reached, and number of attempts.
3. **Proof:** an early answer beside a recent one on the same area, showing what changed.
4. **Repeated mistakes:** grouped by type, such as missed edge cases or unclear communication.
5. **Confidence:** where you were sure but wrong.
6. **Next 7 days:** which areas to practise, and on which days.

With fewer than 3 attempts in an area, the report says "not enough evidence yet" instead of showing a trend.

## The harness loop
```mermaid
flowchart LR
    S[Interview] --> E[Record evidence]
    E --> F[Find the harness's weakest area]
    F --> P[Propose one small change]
    P --> T{Better on fixed tests?}
    T -->|no| X[Reject and log why]
    T -->|yes| H{You approve?}
    H -->|no| X
    H -->|yes| R[Release new version]
    R --> S
    R --> W{Worse in real use?}
    W -->|yes| B[Roll back]
```

## Harness path
Each one starts only when the one before it on this path meets its "done when" test.

| | Milestone | What it adds | Done when |
|---|---|---|---|
| **M0** | Working interviewer | The current HLD and LLD | All checks pass and you finish 3 real voice interviews with saved reports |
| **M1** | Evidence | Every report records the harness version. After the debrief you rate the session 1 to 5 and can flag a bad question, a wrong judgement or a leaked hint | 10 sessions across at least 2 tracks have a version and a rating |
| **M2** | Trusted tests | A fixed set of sample answers with scores you agreed, plus rule checks: one question per turn, about 40 words, no hints, evidence for every score | At least 30 samples; scores land within 1 point of yours on 90% of them; three runs in a row give similar results |
| **M3** | Self-diagnosis | `coach retro` lists the harness's own repeated failures, each linked to the sessions that show it | You agree with at least 4 of its top 5 findings |
| **M4** | Proposed changes | The agent drafts one small change to a skill or track guide, on a Git branch, and tests it against the current version | 3 approved changes beat the current version, and one deliberately bad change is rejected |
| **M5** | Safe release | Approved changes are released with a version number, watched for 5 sessions, and rolled back if results drop | One release and one practice rollback both work from start to finish |
| **M6** | Recursive improvement | The harness reviews its own record of proposals, then improves how it diagnoses, proposes and picks new test cases | Over 10 proposals, the later 5 are accepted more often than the first 5, with the tests no easier |

## How we know it works
Scores given by the interviewer cannot be the main measure, because it could "improve" by marking more generously.

| Measure | Why it is hard to fake |
|---|---|
| Weak spots passed 14 days later, in a new scenario | Shows you remembered and understood |
| Agreement with your scores on the fixed samples | The answers were agreed in advance |
| Rule violations per session | Counted from the transcript |
| Your session rating | Comes from you |
| Results outside the harness, such as real interviews or official GRE practice tests | Independent of this project |

With one user the numbers are small. Treat a change over a few sessions as a hint, not proof, and prefer the fixed tests when the two disagree.

## Safety rules
These hold at every milestone, including M6:
1. **It cannot mark its own exam.** The loop never edits the tests, the agreed scores, the pass marks or these rules. New test cases need your approval.
2. **Some samples stay hidden.** About a third are kept out of proposals and used only for the final check, so changes cannot be tuned to them.
3. **One change at a time.** Otherwise there is no way to tell what helped.
4. **You approve every release.** The loop never merges or pushes by itself.
5. **Everything can be undone.** Each version is a Git commit, and learner data is backed up before any schema change.
6. **Never during an interview.** The loop runs only when you ask for it, so it adds no pauses.
7. **Limited runs.** At most 3 proposals per run, stopping early if none helps, to protect the plan's quota.
8. **Private data stays private.** Tests in Git use invented answers, never your real transcripts or resume.

## Order of work
Finish M0, then use it for real interviews before building more. Then build M1, which is small, because evidence from sessions that were not recorded cannot be recovered. L1 and L2 come next, since they help you directly. M2 to M6 follow. Update the HLD and LLD at the start of each milestone, before writing its code.
