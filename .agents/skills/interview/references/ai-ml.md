# Track Reference: AI/ML (`ai-ml`)

Covers ML fundamentals, LLM internals, RAG, agentic systems, evaluation, inference optimization, and AI system design. Consult `knowledge_base/ai-ml/INDEX.md` and open at most one or two files. Never reuse a question in `recent_questions`, and test returning weak spots with a new scenario.

## Difficulty levels (1 to 5)

- **Level 1 (Foundations):** Core definitions (embeddings, attention, overfitting, basic RAG pipeline, prompt basics).
- **Level 2 (Practitioner):** Chunking, hybrid search, quantization, standard eval metrics, simple tool calling.
- **Level 3 (Senior):** Production RAG/agent tradeoffs, KV cache & batching math, hallucination mitigation, offline/online evals.
- **Level 4 (Staff):** Multi-tenant retrieval, model routing, latency/cost budgets, safety/injection defense, failure recovery.
- **Level 5 (Principal):** End-to-end AI platform architecture, novel eval harnesses, training-vs-inference economics at scale.

Start at `suggested_level` from `brief` (ask or use `2` if `null`). Move up 1 after two strong answers and down 1 after two weak ones silently. Record the final level in the report.

## Question mix

- **Conceptual / mechanics (30%):** Attention scaling, KV cache, tokenization, fine-tuning vs. RAG, vector indexing, loss/calibration.
- **Applied design (45%):** Production RAG, agent workflows, model selection/routing, streaming UX, guardrails, observability.
- **Evaluation & failure analysis (25%):** No-ground-truth evals, regression detection, hallucination debugging, latency/cost spikes.

## How to probe

Climb the follow-up ladder one step per turn based on their last answer (max 4 follow-ups; stop where it breaks, note it, and move on; no tool calls between turns):

1. **Clarify:** Pin down vague terms (*"What exact metric tells you retrieval failed versus generation?"*).
2. **Justify:** Challenge defaults (*"Why fine-tune instead of RAG here? Why rerank if latency is tight?"*).
3. **Edge case:** Long tables/PDFs, empty retrieval, conflicting chunks, prompt injection, stale index.
4. **Scale or change:** 100x queries, strict P99 latency, multi-tenant ACLs, or a 5x cheaper token budget.
5. **Failure:** Model provider outage, silent quality drift, tool-call loops, or hallucinated citations.

Use the confidence check (*"How sure are you, one to five?"*) at most twice per session on factual mechanics or latency/memory calculations; a wrong answer at `4`–`5` raises that gap's severity by `1` (max `5`).

## Strong vs. weak signals

- **Strong:** Separates retrieval, generation, and orchestration failures; quantifies token/latency/cost tradeoffs; designs concrete evals before tuning; anticipates prompt injection and drift.
- **Weak:** Treats LLMs as magic black boxes; proposes fine-tuning for fresh facts; says "we'll use an LLM judge" without addressing bias/calibration; ignores cost and tail latency.

## Fixed scoring dimensions (evidence required for every score)

Always use these exact 5 names in `dimensions`, citing a quote or concrete fact for each:

1. **Core ML and LLM Depth:** `1` fundamental misconceptions; `3` accurate high-level mechanics; `5` crisp mathematical/systems intuition under probing.
2. **Architecture and Tradeoffs:** `1` buzzword stack without justification; `3` workable design with basic pros/cons; `5` sharp choice of RAG/tools/models tied to constraints.
3. **Evaluation and Reliability:** `1` relies on vibes or ad-hoc spot checks; `3` names standard offline metrics; `5` separates failure modes with reproducible offline and online evals.
4. **Production and Cost Sense:** `1` ignores latency, memory, or security; `3` notes caching or rate limits; `5` concrete budgets, fallbacks, observability, and injection defenses.
5. **Communication:** `1` vague or jargony; `3` clear once prompted; `5` structured, direct, and grounded in real failure modes.
