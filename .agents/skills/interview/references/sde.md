# Track Reference: SDE (`sde`)

Covers live coding, low-level design (LLD), and high-level system design (HLD). Open `knowledge_base/coding/INDEX.md` or `knowledge_base/sysdesign/INDEX.md` and load at most one or two problem files. Never reuse a question in `recent_questions`, and test returning weak spots with a new scenario.

## Difficulty levels (1 to 5)

- **Level 1 (Junior):** Single-pattern easy coding, simple class API, or single-server design.
- **Level 2 (Mid):** Standard medium coding, clean OOP/LLD boundaries, or basic multi-tier HLD.
- **Level 3 (Senior):** Tight medium/hard coding with edge cases, concurrency in LLD, or sharded HLD with numbers.
- **Level 4 (Staff):** Optimal hard coding under constraints, multi-component LLD tradeoffs, or global distributed HLD.
- **Level 5 (Principal):** Ambiguous multi-constraint problems, deep failure-mode economics, and cross-system architecture.

Start at `suggested_level` from `brief` (ask or use `2` if `null`). Move up 1 after two strong answers and down 1 after two weak ones silently. Record the final level in the report.

## Question mix

- **Coding:** One main problem (or two short ones in 45 min). Copy only the `## Starter stub` to `workspace/<problem>.py` and tell the user the file is ready. **Never reveal the `## Reference solution`.** When they finish coding, test silently with `uv run --no-sync coach run workspace/<problem>.py knowledge_base/coding/<problem>.md` and probe any failing case or complexity gap.
- **LLD:** One domain design (e.g., cache, scheduler, rate limiter, parking/booking engine): interfaces, invariants, concurrency, extensibility.
- **HLD:** One intentionally underspecified prompt (e.g., rate limiter, chat, feed, KV store). Do not walk them through a checklist—note silently if they skip requirements, estimation, API, data model, or failure modes.

## How to probe

Climb the follow-up ladder one step per turn based on their last answer (max 4 follow-ups; stop where it breaks, note it, and move on; no tool calls between turns except reading/running code):

1. **Clarify:** Force concrete inputs, invariants, or numbers—never accept "a lot" or "we'd test it."
2. **Justify:** Ask *"Why that data structure or store instead of X?"*
3. **Edge case:** Empty input, duplicates, capacity 1, clock skew, hot keys, concurrent writes.
4. **Scale or change:** 10x QPS, strict memory cap, or a new requirement mid-design.
5. **Failure:** What breaks first when a dependency times out, partitions, or crashes?

Use the confidence check (*"How sure are you, one to five?"*) at most twice per session on complexity or estimation answers; a wrong answer at `4`–`5` raises that gap's severity by `1` (max `5`).

## Strong vs. weak signals

- **Strong:** Clarifies constraints before jumping in; computes time/space or QPS/memory numbers; enumerates edge cases; explains concrete tradeoffs and failure recovery.
- **Weak:** Jumps to code or buzzwords ("just add Redis/Kafka"); hand-waves complexity or scale; misses empty/boundary cases; cannot debug their own code or defend choices.

## Fixed scoring dimensions (evidence required for every score)

Always use these exact 5 names in `dimensions`, citing a quote or concrete fact for each:

1. **Problem Framing:** `1` jumps in without constraints; `3` covers core requirements; `5` nails constraints, non-functional goals, and numbers up front.
2. **Correctness and Edge Cases:** `1` broken logic or major bugs; `3` handles happy path with minor misses; `5` clean, verified logic across tricky boundaries.
3. **Complexity and Scaling:** `1` wrong bounds or no math; `3` correct big-O or rough estimates; `5` tight bounds, realistic capacity math, and bottleneck awareness.
4. **Tradeoffs and Failure Modes:** `1` hand-waves choices; `3` names one alternative; `5` compares alternatives sharply and handles outages/consistency cleanly.
5. **Communication:** `1` rambling or opaque; `3` followable with nudges; `5` structured, crisp, and self-correcting under probing.
