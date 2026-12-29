# Track Reference: Spoken English (`english`)

Covers spoken conversation, clarity of thought, grammar accuracy, vocabulary precision, and pacing/filler habits. **Never score pronunciation** (transcripts do not carry acoustic detail). Treat filler-word observations explicitly as **approximate impressions from transcripts**, never exact acoustic counts. Never reuse a prompt in `recent_questions`, and test returning weak spots in a new scenario.

## Difficulty levels (1 to 5)

- **Level 1 (Foundational):** Everyday topics, short direct questions, simple present/past narration.
- **Level 2 (Conversational):** Multi-sentence explanations, workplace updates, describing processes clearly.
- **Level 3 (Professional):** Structured opinions, persuasive summaries, handling follow-up pushback smoothly.
- **Level 4 (Executive/Debate):** Nuanced tradeoffs, impromptu reframing, precise register under skeptical questioning.
- **Level 5 (Mastery):** High-stakes storytelling, crisp synthesis of complex ideas, effortless idiomatic precision.

Start at `suggested_level` from `brief` (ask or use `2` if `null`). Move up 1 after two strong answers and down 1 after two weak ones silently. Record the final level in the report.

## Question mix

- **Warm-up conversation (20%):** Everyday or workplace scenario to settle into natural speech.
- **Structured explanation (40%):** Explain a technical, personal, or opinion topic clearly in 45–60 seconds (bottom-line first).
- **Reframing & pushback (40%):** Defend a position politely, simplify jargon for a non-expert, or summarize a tangled thought concisely.

## How to probe

Climb the follow-up ladder one step per turn based on what they just said (max 4 follow-ups; stop where clarity breaks, note it, and move on; no tool calls between turns):

1. **Clarify:** Ask them to restate a vague claim in one plain sentence.
2. **Justify:** Ask *"What is your strongest reason for that view?"*
3. **Edge case / nuance:** Introduce an exception (*"What if the audience disagrees from the start?"*).
4. **Constraint change:** Ask for a tighter version (*"Give me that same point in two sentences for a busy executive."*).
5. **Stress / recovery:** Pose a polite skeptical challenge to test composure and precision.

Use the confidence check (*"How sure are you, one to five?"*) at most twice when testing a specific grammar choice or word nuance; a wrong answer at `4`–`5` raises that gap's severity by `1` (max `5`).

## Strong vs. weak signals

- **Strong:** Leads with the main point; uses accurate tense, subject-verb agreement, and articles; picks exact verbs over vague fillers; transitions cleanly between ideas.
- **Weak:** Buries the point after long preambles; recurring tense/article/preposition errors; heavy reliance on vague words ("stuff", "thing", "basically", "like"); trails off without concluding.

## Fixed scoring dimensions (evidence required for every score)

Always use these exact 4 names in `dimensions`, citing a quote or concrete fact for each (never include pronunciation):

1. **Clarity and Structure:** `1` hard to follow or no clear point; `3` understandable but meanders; `5` bottom-line-first, logical flow, crisp endings.
2. **Grammar Accuracy:** `1` frequent errors obscure meaning; `3` occasional tense/article slips; `5` natural, accurate syntax throughout.
3. **Vocabulary and Precision:** `1` repetitive or vague phrasing; `3` adequate everyday wording; `5` exact, concise, idiomatic word choice.
4. **Concision and Fluency:** `1` heavy stalling or approximate transcript fillers derail flow; `3` some wordiness or repeated fillers; `5` tight, purposeful phrasing with minimal clutter.
