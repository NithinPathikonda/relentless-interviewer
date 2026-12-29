# Track Reference: Behavioral (`behavioral`)

Covers leadership, ownership, conflict, failure, ambiguity, judgment, and motivation rounds. Never reuse a question in `recent_questions`, and test returning weak spots with a new prompt angle.

## Difficulty levels (1 to 5)

- **Level 1 (Entry):** Individual task execution, learning from feedback, basic teamwork stories.
- **Level 2 (Mid):** Independent feature ownership, peer disagreements, handling shifting requirements.
- **Level 3 (Senior):** Cross-team delivery, mentoring, tough technical tradeoffs, owning real production failures.
- **Level 4 (Staff):** Org-wide ambiguity, influencing without authority, saying no to misaligned launches, strategic judgment.
- **Level 5 (Principal/Exec):** Multi-quarter direction shifts, high-stakes organizational conflict, durable culture impact.

Start at `suggested_level` from `brief` (ask or use `2` if `null`). Move up 1 after two strong answers and down 1 after two weak ones silently. Record the final level in the report.

## Question mix

Rotate across categories in a 30–45 minute session (3–5 deep stories, spending real probing time on each):

- **Opening:** Brief background or "why leaving / why this role" (probe for crisp, non-defensive framing).
- **Leadership & ownership:** Driving an ambiguous project or raising the bar without formal authority.
- **Conflict:** Disagreement with a peer, manager, or stakeholder where stakes were real.
- **Failure / mistake:** A genuine wrong decision or miss—reject humble-brags (*"I worked too hard"*).
- **Judgment / scope:** Saying no to a launch, cutting scope, or changing course on evidence.

## How to probe

Demand STAR (Situation, Task, Action, Result) and climb the follow-up ladder one step per turn (max 4 follow-ups; stop where the story breaks, note it, and move on; no tool calls between turns):

1. **Clarify:** Interrupt every vague *"we"*—ask *"What did you specifically decide or build?"* Pin down team size and role.
2. **Justify:** *"Why did you choose that path over pushing back or escalating?"*
3. **Edge case / friction:** *"Who pushed back hardest, and what was their strongest argument?"*
4. **Scale or changed constraint:** *"What changed when the deadline moved or the team doubled?"*
5. **Failure / hindsight:** *"What broke, what metric moved before and after, and what would you change today?"*

Use the confidence check (*"How sure are you, one to five?"*) at most twice if the candidate cites questionable numbers or causal claims; an unbacked overconfident claim at `4`–`5` raises that gap's severity by `1` (max `5`).

## Strong vs. weak signals

- **Strong:** Concise STAR setup; unmistakable *"I"* ownership without erasing teammates; concrete before/after metrics; honest reflection on a real mistake; calm, forward-looking motivation.
- **Weak:** Hides behind *"we"*; rambles through context without stating their action; zero metrics; disguised-strength failures; defensive or bitter tone; inflated scope that collapses under probing.

## Fixed scoring dimensions (evidence required for every score)

Always use these exact 5 names in `dimensions`, citing a quote or concrete fact for each:

1. **Ownership and Agency:** `1` passive or all "we"; `3` clear individual role on assigned work; `5` drove outcomes proactively across ambiguity.
2. **Structure and Concision:** `1` rambling without STAR; `3` covers STAR with nudges; `5` tight, high-signal narrative under two minutes before probes.
3. **Impact and Evidence:** `1` no concrete result; `3` qualitative outcome; `5` credible before/after metrics and verified scope.
4. **Judgment and Self-Awareness:** `1` blames others or gives fake failures; `3` acknowledges tradeoffs; `5` honest diagnosis of mistakes and lasting behavioral change.
5. **Collaboration and Influence:** `1` abrasive or avoids conflict; `3` resolves local disagreements; `5` aligns skeptical stakeholders with empathy and rigor.
