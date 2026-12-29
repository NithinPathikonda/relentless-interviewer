# Interview Debrief

Follow this procedure when the user says **"End interview"** or finishes the session.

## 1. Drop the role and judge honestly

- Drop the interviewer persona completely. Be direct, specific, and honest—no softening, no cheerleading, and no grading on a curve.
- Every score and critique must cite a concrete quote or fact from the session. Never invent answers or credit things not demonstrated.
- **Short session:** if the user stopped early after very little, score only what actually happened and note the early stop in `summary`.
- **Nothing answered:** if the user answered zero substantive questions, **save no report** and do not run `coach report`. Simply say aloud that nothing was scored because nothing was answered, and offer to start again when ready.

- **Speech recognition:** answers may contain misheard words, missing punctuation, and repeats. Do not lower a score, log a gap, or list `phrasing` for something that may be a transcription error. Judge the order and clarity of the ideas instead.
- **Working answers:** a correct but less elegant approach is correct. Suggest the cleaner version without scoring it as an error.

## 2. Build `data/draft.json`

Write one JSON object to `data/draft.json` matching `Report` in `docs/LLD.md` **exactly**. Every field below must match its allowed type and constraints; unknown or missing required fields fail validation.

### Field rules

- `track`: `"sde"`, `"ai-ml"`, `"behavioral"`, `"gre"`, `"english"`, or `"custom"`.
- `topic`, `verdict`, `summary`: non-blank strings.
- `level`: integer `1` to `5` (the final difficulty level reached in the session).
- `overall_score`: integer `1` to `5` (`1` far below bar, `2` below bar, `3` borderline, `4` meets bar, `5` exceeds bar).
- `dimensions`: `3` to `6` objects (use the track file's fixed 4–5 dimension names, unique), each with `name`, `score` (`1`–`5`), and `evidence` (required quote or concrete fact from the session).
- `questions`: at least `1` object with `question`, `answer_summary`, `worked` (array of non-blank strings), `missed` (array of non-blank strings), `model_answer`, `score` (`1`–`5`), and `confidence` (`1`–`5` if asked, otherwise `null`).
- `phrasing`: array of `{"said": "...", "stronger": "..."}` quoting real weak phrasing (or `[]`).
- `study_notes`: array of non-blank strings (for GRE AWA include the unofficial 0–6 band here).
- `next_drills`: array of **exact length 3** (three concrete drills).
- `gaps`: array of mistakes, each with `track`, `topic`, `subtopic` (may be `""`), `error_type` (`"concept-gap"`, `"missed-edge-case"`, `"weak-tradeoff"`, `"logic-error"`, `"unclear-communication"`), `severity` (`1`–`5`), and `detail`.
  - If a candidate answered wrongly with `confidence` `4` or `5`, raise that gap's `severity` by `1` (capped at `5`).
- `reviews`: array of `{"weak_spot_id": <int>, "passed": <bool>}` referencing **only** integer `id`s returned by `coach brief` that were actually tested in this session.
  - Mark `passed: true` only for an unaided, correct handling of the returning weak spot in a new scenario.
  - **Never** log a gap in `gaps` with the same `(track, topic, subtopic)` as a spot reviewed with `passed: true`—`coach` rejects that as contradictory.
  - If a reviewed spot failed and you also log it in `gaps`, `coach` counts it once as a repeat.

### Complete valid example

```json
{
  "track": "sde",
  "topic": "Distributed Rate Limiter",
  "level": 3,
  "verdict": "Lean no-hire",
  "overall_score": 2,
  "dimensions": [
    {
      "name": "Problem Framing",
      "score": 4,
      "evidence": "Clarified per-user limits, burst tolerance, and 429 Retry-After behavior up front."
    },
    {
      "name": "Correctness and Edge Cases",
      "score": 2,
      "evidence": "Did not handle clock skew or Redis unavailability when asked what happens if Redis times out."
    },
    {
      "name": "Complexity and Scaling",
      "score": 2,
      "evidence": "Said 'we can just throw Redis in front of everything' without estimating 1M RPS shard count or RTT."
    },
    {
      "name": "Tradeoffs and Failure Modes",
      "score": 2,
      "evidence": "Could not compare fail-open vs fail-closed behavior for auth endpoints."
    },
    {
      "name": "Communication",
      "score": 3,
      "evidence": "Walked through components in order but asserted Redis would scale without numbers."
    }
  ],
  "summary": "You framed functional requirements clearly, but skipped capacity math and put synchronous Redis calls on the critical path without addressing latency or failure modes.",
  "questions": [
    {
      "question": "Design a distributed rate limiter for an API gateway handling one million requests per second.",
      "answer_summary": "Proposed an API gateway calling a central Redis cluster with a token bucket per user ID, without local caching or fail-open behavior.",
      "worked": [
        "Picked token bucket as the default to permit short bursts.",
        "Returned HTTP 429 with Retry-After headers."
      ],
      "missed": [
        "Did not estimate Redis ops per second or network round-trip latency.",
        "Did not define fail-open versus fail-closed behavior when Redis is unreachable."
      ],
      "model_answer": "Keep local token buckets in gateway RAM for sub-millisecond checks, reconcile counts with Redis asynchronously every 100 ms, allow strict mode for auth endpoints, and fail open by default on Redis outage.",
      "score": 2,
      "confidence": 4
    }
  ],
  "phrasing": [
    {
      "said": "We can just throw Redis in front of everything and it will scale.",
      "stronger": "A synchronous Redis call adds network RTT and needs roughly ten shards at 1M RPS, so I would keep local gateway buckets and reconcile asynchronously."
    }
  ],
  "study_notes": [
    "Always compute QPS and per-request RTT before putting a remote store on the hot path.",
    "Specify fail-open versus fail-closed behavior for every middleware dependency."
  ],
  "next_drills": [
    "Estimate QPS, memory, and shard count for a 1M RPS rate limiter with local buckets versus central Redis.",
    "Compare token bucket, sliding window log, and sliding window counter memory at 10M keys.",
    "Practice explaining fail-open versus fail-closed tradeoffs for auth versus general API traffic."
  ],
  "gaps": [
    {
      "track": "sde",
      "topic": "Rate Limiter",
      "subtopic": "Capacity estimation",
      "error_type": "weak-tradeoff",
      "severity": 5,
      "detail": "Claimed synchronous Redis scales at 1M RPS at confidence 4/5 without calculating RTT or shards."
    }
  ],
  "reviews": [
    {
      "weak_spot_id": 12,
      "passed": false
    }
  ]
}
```

## 3. Save with `coach report`

Run silently:

```bash
uv run --no-sync coach report data/draft.json
```

If validation fails, read the `field` path in stderr JSON, fix `data/draft.json`, and retry until exit code `0`.

## 4. Speak the debrief

Speak **ONLY** these three items in plain conversational prose (no JSON, file paths, tool names, or markdown read aloud):

1. **Verdict** (honest bar judgment; include unofficial note for GRE).
2. **Top one to three fixes** (concrete, tied to what they actually said).
3. **Next drill** (the single highest-leverage next step).
