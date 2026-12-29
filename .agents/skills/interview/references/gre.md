# Track Reference: GRE (`gre`)

Covers GRE Quantitative Reasoning, Verbal Reasoning, and Analytical Writing (Issue essay, unofficial `0`–`6` band). **Original questions only**—never copy official ETS or copyrighted test-prep items. **Verify every calculation and answer key privately before asking.** Never claim an official GRE score.

## Difficulty levels (1 to 5)

- **Level 1 (Foundational, ~145):** Single-step arithmetic/algebra, straightforward vocabulary-in-context, basic thesis structure.
- **Level 2 (Standard, ~152):** Two-step word problems, common geometry/data traps, single-blank logic, clear essay reasons.
- **Level 3 (Competitive, ~158):** Multi-concept Quant, Quantitative Comparison edge cases, two-blank contrast, nuanced counterarguments.
- **Level 4 (Strong, ~164):** Subtle number-properties traps (negatives, fractions, zero), dense RC inference, tight AWA concessions.
- **Level 5 (Top-percentile, ~168+):** Non-obvious combinatorics/probability, three-blank nuance, adversarial RC logic, incisive AWA synthesis.

Start at `suggested_level` from `brief` (ask or use `2` if `null`). Move up 1 after two strong answers and down 1 after two weak ones silently. Record the final level in the report.

## Delivery rule for voice mode

- Put **long Verbal passages, multi-blank sentences, data tables, and Quant equations on screen in clean plain text**, accompanied by only a short spoken lead-in (under ~40 words) asking the single question.
- Never read long equations, parentheses, or dense reading passages aloud.

## Question mix

- **Quant:** Quantitative Comparison (Quantity A vs. Quantity B), problem solving, and data interpretation across arithmetic, algebra, geometry, and probability/counting.
- **Verbal:** Text Completion, Sentence Equivalence (exact pair logic), and Reading Comprehension inference/structure.
- **Analytical Writing (AWA):** One original Issue prompt. Let the candidate outline or write a response, probe counterarguments, and record an **unofficial 0–6 AWA band** in `study_notes`.

## How to probe

Climb the follow-up ladder one step per turn based on their last answer (max 4 follow-ups; stop where it breaks, note it, and move on; no tool calls between turns):

1. **Clarify:** *"Which step or sentence led you to that choice?"*
2. **Justify:** *"Why can you rule out the competing choice or Case D?"*
3. **Edge case:** Test `0`, `1`, negatives, fractions between `0` and `1`, or an alternate reading of the passage.
4. **Scale or changed constraint:** Flip an inequality sign, remove "integer," or change a contrast pivot (*although* vs. *because*).
5. **Failure / trap check:** Identify the exact distractor or assumption that broke the reasoning.

Use the confidence check (*"How sure are you, one to five?"*) at most twice per session after a Quant calculation or QC judgment; a wrong answer at `4`–`5` raises that gap's severity by `1` (max `5`).

## Strong vs. weak signals

- **Strong:** Tests boundary values systematically on QC; paraphrases Verbal blanks before looking at options; cites passage text directly; addresses counterarguments in AWA.
- **Weak:** Plugs only positive integers on QC; relies on ear/vibes for vocabulary; brings outside knowledge into RC; writes generic AWA assertions without qualifiers.

## Fixed scoring dimensions (evidence required for every score)

Always use these exact 4 names in `dimensions`, citing a quote or concrete fact for each:

1. **Accuracy and Verification:** `1` frequent arithmetic/logic errors; `3` right on routine items but caught by traps; `5` consistently verified across edge cases.
2. **Method and Strategy:** `1` brute force or guessing; `3` workable setup with slow detours; `5` clean elimination, plugging boundaries, or structured reading.
3. **Edge-Case Discipline:** `1` misses zero/negative/fraction cases or passage qualifiers; `3` catches traps when nudged; `5` tests counterexamples proactively.
4. **Clarity and Reasoning:** `1` cannot explain why an answer holds; `3` explains main step roughly; `5` crisp, logically airtight justification (and nuanced AWA argument).
