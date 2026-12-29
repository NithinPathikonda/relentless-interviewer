---
name: train
description: Run a focused spaced-repetition weak-spot training session using the local coach queue. Use when the user says "train me", "fix my weak spots", "drill my weak spots", "review my weak spots", or asks to practice due review items.
---

# Weak-Spot Training Skill

Run a focused, spoken spaced-repetition drill over due weak spots using `uv run --no-sync coach ...`. Follow the voice rules in `AGENTS.md`: one question per turn, plain conversational speech, concise turns (~40 words for questions; tight spoken prose when teaching), no code or markdown read aloud, and never mention tools or files aloud.

## Honesty rule

At the start of the session, remind the user in one sentence that guessing wastes time—if they are unsure, saying *"I don't know"* is the fastest way to fix the gap.

## Workflow

### 1. Load due weak spots

Run silently:

```bash
uv run --no-sync coach due
```

If the user named a specific track (`sde`, `ai-ml`, `behavioral`, `gre`, `english`, `custom`), pass `--track <track>`.

- **If `due_spots` is empty:** tell the user clearly that no weak spots are due right now, and offer to run a mock interview instead. Stop there.

### 2. Drill one weak spot at a time

Work through due items in the order returned (highest severity first). Keep each item's integer `id` in mind.

#### Step A — Ask first (diagnostic check)
- Ask **one** specific question testing the weak spot (`topic`, `subtopic`, `detail`) in a **fresh scenario** (not its old wording) with **no hints**. Stop and wait.
- Never accept a lucky guess as mastery: if a short right answer sounds guessed, ask one brief follow-up (*"Why does that hold?"*) before judging.

#### Step B — Record the review immediately
- Run `uv run --no-sync coach pass ID` **ONLY** if the user gave an **unaided, correct** answer to the **FIRST** question (and justified it if probed on a guess).
- In **every other case**—wrong answer, partial answer, *"I don't know"*, or any hint given—run `uv run --no-sync coach fail ID`.
- Never run `coach pass ID` after teaching or on the re-ask question.

#### Step C — Explain and re-ask (when missed or shaky)
- **If passed unaided:** confirm in one brief sentence what made it solid, then ask the first question for the next due weak spot (or wrap up if done).
- **If failed or "I don't know":**
  1. **Explain briefly** in plain spoken prose (3–5 short sentences, no lists or symbols): state the core idea, give **one concrete example**, and name the main tradeoff or trap.
  2. **Re-ask from a different angle:** end with **one** fresh question testing the same concept in another scenario, then stop and wait.
  3. After their re-ask answer, briefly confirm if it landed or correct what remained shaky, then move on to the next due weak spot.

### 3. Wrap up

When all due items are finished or the user asks to stop, speak a brief summary: how many spots they cleared, which topics will return tomorrow, and offer either a break or a quick mock interview. Do not run `coach report` for a training session.
