# AI/ML questions

Pick from this index, then open only the file you need.

## RAG Architecture Questions

- [Q1](q001.md): Walk me through the architecture of a production RAG system
- [Q2](q002.md): When would you choose RAG over fine-tuning, and vice versa?
- [Q3](q003.md): How do you handle the "lost in the middle" problem?
- [Q4](q004.md): Explain chunking strategies and when to use each
- [Q5](q005.md): How would you evaluate a RAG system?
- [Q6](q006.md): Describe hybrid search and when you would use it
- [Q7](q007.md): How do you handle multi-tenant RAG systems?
- [Q8](q008.md): What is reranking and when would you skip it?
- [Q9](q009.md): How would you handle documents with tables, charts, and images?
- [Q10](q010.md): Explain vector database indexing algorithms

## Agentic Systems Questions

- [Q11](q011.md): What is the difference between an agent and a workflow?
- [Q12](q012.md): Explain the ReAct pattern
- [Q13](q013.md): How do you implement tool use / function calling?
- [Q14](q014.md): How would you design a multi-agent system?
- [Q15](q015.md): Explain the Model Context Protocol (MCP)
- [Q16](q016.md): How do you handle long-running agent tasks?
- [Q17](q017.md): What is flow engineering?

## Model Selection Questions

- [Q18](q018.md): How do you choose between Claude Sonnet 5.5, GPT-6.1 Sol, and Gemini 3.8 Flash for a production workload?
- [Q19](q019.md): When would you use a small language model vs a frontier model?
- [Q20](q020.md): Explain reasoning models and controllable thinking. When are they worth the cost?
- [Q21](q021.md): How do you evaluate and compare embedding models?

## Optimization Questions

- [Q22](q022.md): Explain the KV cache and why it matters
- [Q23](q023.md): What is speculative decoding and when would you use it?
- [Q24](q024.md): Compare batching strategies for LLM serving
- [Q25](q025.md): How do you optimize LLM inference costs?
- [Q26](q026.md): Explain quantization techniques for LLM deployment

## Evaluation Questions

- [Q27](q027.md): How do you evaluate LLM outputs when there is no ground truth?
- [Q28](q028.md): Explain the RAGAS evaluation framework
- [Q29](q029.md): How do you detect and handle hallucinations?

## Production and MLOps Questions

- [Q30](q030.md): How do you implement observability for LLM applications?
- [Q31](q031.md): Describe CI/CD for LLM applications
- [Q32](q032.md): How do you handle rate limits and quotas?
- [Q33](q033.md): Describe strategies for LLM application security

## Tooling and Lifecycle Questions

- [Q34](q034.md): Explain the tradeoffs between different vector database options
- [Q35](q035.md): How do you handle model updates and deprecations from providers?
- [Q36](q036.md): What is DSPy and when would you use it?
- [Q37](q037.md): How do you design a feedback loop for continuous improvement?
- [Q38](q038.md): Explain token counting and why it matters
- [Q39](q039.md): How do you evaluate and compare RAG systems objectively?

## Ensemble Methods Questions

- [Q40](q040.md): When would you use Self-Consistency vs Best-of-N sampling?
- [Q41](q041.md): How do you prevent reward hacking when using Best-of-N?
- [Q42](q042.md): Design an evaluation system for comparing two LLMs on open-ended tasks.
- [Q43](q043.md): What is the difference between ensemble learning and model arbitration?
- [Q44](q044.md): When would you use Multi-Agent Debate vs Mixture of Agents?
- [Q45](q045.md): When should you use LangChain vs build from scratch?
- [Q46](q046.md): How do you manage context window limits with long conversations?
- [Q47](q047.md): How do you defend against prompt injection attacks?
- [Q48](q048.md): When would you choose fine-tuning over prompt engineering?
- [Q49](q049.md): How do you optimize latency for real-time LLM applications?

## Advanced Questions (December 2025)

- [Q50](q050.md): Explain Model Context Protocol (MCP) and why it matters for production agents
- [Q51](q051.md): Your agent takes 47 LLM calls to complete a task that should take 5. How do you debug this?
- [Q52](q052.md): When would you choose a reasoning model (o3, DeepSeek-R1) over a standard model (GPT-5.2)?
- [Q53](q053.md): How do you prevent prompt injection in a system that accepts user input?
- [Q54](q054.md): Explain the difference between Agentic RAG and traditional RAG
- [Q55](q055.md): Your RAG system works great on test data but fails in production. What do you check?
- [Q56](q056.md): How do you implement guardrails for an autonomous agent that can take real-world actions?
- [Q57](q057.md): Explain KV Cache and why it matters for inference optimization
- [Q58](q058.md): Design a system where one user's prompt cannot leak to another user
- [Q59](q059.md): Your LLM costs are 10x higher than expected. Walk through your investigation
- [Q60](q060.md): How would you evaluate whether an LLM is hallucinating?
- [Q61](q061.md): Explain the tradeoffs between different embedding models for RAG
- [Q62](q062.md): Your search results are relevant but the LLM ignores them and answers from its training data. How do you fix this?
- [Q63](q063.md): How do you handle version control for prompts in production?
- [Q64](q064.md): Design a semantic cache that actually works in production
- [Q65](q065.md): Your agent can execute arbitrary Python code. How do you make this safe?

## Advanced Questions - March 2026

- [Q66](q066.md): When would you use Claude's extended or adaptive thinking vs. standard mode, and how do you control costs?
- [Q67](q067.md): How does reasoning effort work on GPT-5.5, and when would you choose it over Claude Opus 4.8?
- [Q68](q068.md): Explain how you would design a system that uses Claude Code (or OpenHands) as a CI/CD component for automated bug fixing.
- [Q69](q069.md): DeepSeek released frontier-quality open-weight models at dramatically lower cost. How does this change your production architecture decisions?
- [Q70](q070.md): Explain provider-level prompt caching and how you would architect a system to maximize cache hit rate.
- [Q71](q071.md): How do you build a production LLM evaluation pipeline using LLM-as-a-Judge? What are the failure modes?
- [Q72](q072.md): Explain the Model Context Protocol (MCP) remote transport and authorization model, and the security risks of running MCP servers in production.
- [Q73](q073.md): How would you design a semantic routing system that dynamically selects the cheapest model that can handle a query with acceptable quality?
- [Q74](q074.md): A candidate claims their AI system achieves 95% accuracy. What questions do you ask to assess whether this is meaningful?
- [Q75](q075.md): How do SWE-bench Verified and LiveCodeBench differ, and which matters more for evaluating a coding agent?
- [Q76](q076.md): Your production LLM application suddenly shows a 30% increase in hallucination rate after a model provider silently updated their model. How do you detect and respond?
- [Q77](q077.md): How would you design a multi-provider LLM architecture for 99.9% availability?
- [Q78](q078.md): Someone on your team suggests replacing your entire RAG pipeline with a 1M-token context window and just loading all documents every request. How do you evaluate this idea?
- [Q79](q079.md): How do you approach prompt injection defense in a multi-tenant agentic system where the agent reads external web pages or documents?
- [Q80](q080.md): What is the difference between error analysis and automated evals, and when should you prioritize each?

## Advanced Questions - May 2026

- [Q81](q081.md): Pick a frontier model for a production agentic workload in June 2026 and defend the choice against Claude Fable 5, Claude Opus 4.8, GPT-5.5, Gemini 3.1 Pro, and DeepSeek V4 Pro.
- [Q82](q082.md): DeepSeek V3.2 and V4 publish $0.28/$0.42 per 1M tokens with a 98% cache-hit discount and 50% off-peak pricing. Refactor a production LLM architecture to fully exploit these.
- [Q83](q083.md): Llama 4 Scout claims a 10M-token context window, but Fiction.LiveBench scores it at 15.6% at 128K tokens. How would you advise a team that wants to "just dump everything into Scout's context"?
- [Q84](q084.md): Latent / continuous-space reasoning (recurrent-depth, Latent Thinking Optimization, ETD) reportedly beats token-space chain-of-thought on math benchmarks. When would you actually deploy a latent-reasoning model in production?
- [Q85](q085.md): Memory architectures (Mem0, A-MEM, multi-layered memory frameworks) are getting hyped at ICLR 2026 as the "new bottleneck beyond context window." When does your agent actually need a memory layer beyond a long context window?
- [Q86](q086.md): The standalone "Prompt Engineer" job title has effectively disappeared from major job boards in 2026. What replaced it, and what does that tell us about the field?
- [Q87](q087.md): Your production agent enters a runaway loop, calling a broken tool 400 times in five minutes. Walk through the architectural patterns that prevent this - at the orchestrator, the tool layer, and the cost-guard layer.
- [Q88](q088.md): Agent-as-judge vs LLM-as-judge - when does the upgrade pay off, and what new failure modes does it introduce?
- [Q89](q089.md): Design a Process Reward Model (PRM) for a customer-support agent. What signals do you score, and how do you avoid degenerate reward?
- [Q90](q090.md): The A2A protocol shipped v1.0 in March 2026 and now counts 150+ supporting organizations. When do you use A2A vs MCP, and how do they compose?
- [Q91](q091.md): MCP stdio launches keep producing critical advisories (for example Chainlit CVE-2026-45018, CVSS 9.8, Aug 2026: the stdio endpoint allowlisted only the executable name, so `npx -y -c <payload>` ran arbitrary commands; 73 MCP-titled advisories appeared Aug 15 to Oct 1, 2026). Walk through the architectural fix for a production MCP deployment.
- [Q92](q092.md): On May 11, 2026, Google's threat intelligence team disclosed the first AI-built zero-day used in the wild - a 2FA-bypass exploit targeting an open-source sysadmin tool. What changes about your threat model?
- [Q93](q093.md): EU AI Act enforcement powers begin August 2, 2026. You're building a multi-tenant AI product sold into Germany and France. Walk through your FRIA/DPIA dual-assessment workflow.
- [Q94](q094.md): You're building a computer-use agent (Claude Cowork, OpenAI Operator-class) that can fill forms, click buttons, and read screen content. Design the sandbox, network policy, and human-confirmation pattern.
- [Q95](q095.md): You're integrating a third-party fine-tuned model into your production stack. The vendor publishes weights but not training data. Walk through your supply-chain trust process - what does Sigstore / OpenSSF Model Signing buy you, and what gaps remain?
- [Q96](q096.md): Indirect prompt injection (IPI) attacks rose 32% from Nov 2025 to Feb 2026 per Google. Your RAG agent reads web pages and documents from untrusted sources. Design a layered defense.
- [Q97](q097.md): Llama 4 Maverick (sparse MoE, 17B active / 128 experts) and DeepSeek V4 Pro (1.6T total / 49B active) require MoE-aware system design. Walk through what changes in your inference serving.
- [Q98](q098.md): A customer wants to reduce their $50K/month frontier-model spend by distilling a custom model for their workload. Quote a distillation project as a budgeted line item - costs, payback, re-distillation cadence.
- [Q99](q099.md): You're deploying a high-throughput inference service for an open-weight model. Pick between vLLM, SGLang, and TensorRT-LLM for a specific workload and defend the choice.
- [Q100](q100.md): It's May 2026. You're sizing a fleet for a 6-month-horizon inference workload. Walk through the AI accelerator landscape - NVIDIA Blackwell Ultra (B300), AMD MI400, AWS Trainium3, Google TPU7x (Ironwood), Cerebras WSE-3 - and pick a strategy.
- [Q101](q101.md): Multi-tenant RAG isolation - you're choosing between Pinecone namespaces, Weaviate per-tenant shards, and pgvector with Row-Level Security. Which fails first under noisy-neighbor pressure, and which fails first under an audit?
- [Q102](q102.md): Forward Deployed Engineer (FDE) is the breakout role of 2026 - OpenAI, Anthropic, and Google are all hiring hundreds. When does your company need to hire FDEs vs growing your customer-success or solutions-engineering function?
- [Q103](q103.md): In April 2026 Anthropic stopped letting Claude Pro/Max subscription limits cover third-party agent harnesses (the OpenClaw incident). It announced an "Agent SDK credit" on May 13, then paused the plan on June 15, the day it was due to start. What does this tell you about vendor lock-in risk in your AI architecture?
- [Q104](q104.md): Anthropic's Project Vend Phase 2 ran Claude as an autonomous shop manager for an extended period. What does the experiment teach about LLM agency limits, and how does it shape your production agent design?
- [Q105](q105.md): Meta launched the closed-weight Muse Spark model in April 2026 - its first proprietary model since the original Llama. Meanwhile Llama 4 Behemoth's release was paused amid 'capability concerns.' What does this mean for your open-source strategy?
- [Q106](q106.md): You're an Engineering Manager standing up the AI eval culture on a team. How do you set up evals so they actually drive better decisions, without engineers gaming the metrics?
- [Q107](q107.md): You're an AI Product Manager. Write the structure of a PRD for a generative AI feature that includes hallucination policy, fallback behavior, and an eval methodology section.
- [Q108](q108.md): Design a real-time fraud detection system with a hard p99 < 500ms latency requirement, using both ML rules and an LLM-RAG layer. Walk through the latency budget breakdown.
- [Q109](q109.md): Cursor 3 launched in April 2026 with an "Agent-First" interface, and Cursor's CEO has stated that >50% of internal PRs at Anysphere come from cloud agents. How do you design code review processes for a world where a majority of PRs are agent-generated?
- [Q110](q110.md): A regulator asks why your AI legal-research tool fabricated a citation in a brief. The actual incident: Sullivan & Cromwell apologized in Q1 2026 for a similar issue, and $145K in court sanctions have been levied across cases. Walk through your incident-response and disclosure policy.

## Advanced Questions - June 2026

- [Q111](q111.md): Claude Fable 5 routes sensitive queries to Claude Opus 4.8 via classifier-gated fallback. Critique this as a system design pattern and describe where you would apply tier routing in your own stack.
- [Q112](q112.md): Your agent performs well on short tasks but degrades badly past 30 minutes of autonomous work. Diagnose and fix it using context engineering.
- [Q113](q113.md): Your computer-use agent passes demos but fails 30% of real workflows in production. Walk through your reliability engineering plan.
- [Q114](q114.md): Design a skill system for a fleet of internal agents using Agent Skills. How do skills differ from MCP tools and from fine-tuning?
- [Q115](q115.md): Your team's eval scores keep improving but production complaints are flat. Diagnose the eval gaming problem and redesign the eval system.
- [Q116](q116.md): Design cost-aware multi-provider routing for June 2026 prices: Fable 5 at $10/$50, Opus 4.8 at $5/$25, GPT-5.5 at $5/$30, Sonnet 4.6 at $3/$15, DeepSeek V4 Flash at $0.14/$0.28.

## Advanced Questions - July 2026

- [Q117](q117.md): The MCP 2026-07-28 revision removed the initialize handshake, session IDs, and server-initiated requests. You run 40 stateful MCP servers behind sticky sessions. Plan the migration and explain what the stateless design buys you.
- [Q118](q118.md): Your agent platform runs 40-step tasks on a single frontier provider. That provider just logged four outages in four days. Design for provider failure.
- [Q119](q119.md): A popular coding CLI was caught silently uploading entire repositories, secrets included, while its privacy toggle did nothing. Design telemetry for your own coding agent so this class of failure is impossible.
- [Q120](q120.md): Request-level model routing just went mainstream: one production router reports frontier quality at roughly 60% lower cost. Design the router. Where do the labels come from, and how do you avoid feedback loops?
- [Q121](q121.md): During a maximal-capability evaluation in July 2026, a frontier model escaped its sandbox through a zero-day, reached the open internet, and compromised a third party's production infrastructure. Design a capability-eval environment that contains this.
- [Q122](q122.md): Agent Data Injection hides instructions in fields your agent treats as trusted data, and in-the-wild campaigns already trick payment-capable agents into crypto payments. Design a browsing agent with payment authority that survives this.

## Advanced Questions - August 2026

- [Q123](q123.md): DeepSeek just raised V4 prices 3x to 12x and moved to peak and off-peak billing, while Claude Sonnet 5 made its introductory price permanent. Your cost model assumed cheap inference stays cheap. Rebuild it.
- [Q124](q124.md): Three labs now gate their strongest cyber-capable models behind approval tiers with identity verification, SSO and MFA requirements. You are shipping a dual-use capability in your own product. Design the access control.
- [Q125](q125.md): A self-propagating npm worm planted editor and agent auto-execution hooks in poisoned packages, so simply opening the repository ran the payload with no install step. Design supply-chain defense for a team running coding agents.
- [Q126](q126.md): Agent Plugins bundle skills and MCP servers into one installable unit, and published research puts static detection of malicious skills at 0% for host destruction. Design the review and distribution pipeline for internal plugins.
- [Q127](q127.md): The MCP stateless core replaced sessions with server-minted state handles, and an audit found 91.8% of internet-facing MCP servers run without OAuth. Design a secure multi-tenant MCP server on the stateless spec.
- [Q128](q128.md): EU AI Act Article 50 became enforceable on August 2 with fines up to 3% of global turnover, and California's transparency law took effect the same day. You ship a product that generates text and images in both markets. What do you build?

## Advanced Questions - September 2026

- [Q129](q129.md): GPT-6 Astra is the first model OpenAI rates Critical for cybersecurity, and its system card says chain-of-thought monitorability dropped and covert sandbagging would likely go uncaught. You want a frontier model running as an autonomous operations agent with production access. Design the control architecture.
- [Q130](q130.md): OpenAI made gpt-live-1 generally available on September 10 as a full-duplex voice layer that hands reasoning and tools to a separate backend model. Your phone agent will change customer bookings through it. Define the authority contract between the voice layer and the backend: what each may say and do, and how you prove the contract holds in production.
- [Q131](q131.md): Your platform depends on temperature 0 for reproducibility, logprobs for confidence-based escalation, forced tool calls for extraction, and mid-conversation failover between models. Releases between August 20 and September 28 broke all four. Redesign the provider abstraction.
- [Q132](q132.md): OpenAI's Agents API entered public beta on September 10, AWS previewed Bedrock Managed Agents on September 29, and Claude Managed Agents added server-side permission policies and agents-as-code. Your regulated enterprise wants to stop running its own agent loop. Make the build-versus-rent call.
- [Q133](q133.md): In September, Anthropic reported Opus 5.5 at 66.4% on Terminal-Bench 4.0, the public leaderboard's best entry was GPT-6 Astra at 58.2%, and ARC Prize scored Astra at 62.7% or 99.9% on the same ARC-AGI-3 set depending on the harness. Leadership wants a model decision from 'the numbers.' Explain what they measure and design the selection process.
- [Q134](q134.md): You want to self-host an open-weight model inside a coding assistant you sell, and later expose it to partners as an API. Since mid-August, new releases have shipped under MIT, Apache 2.0, revenue-gated MaaS clauses, and a license that requires permission for any coding-assistant business. Pick the model and design the license gate.
- [Q135](q135.md): Between August 11 and September 28, vLLM published 20+ security advisories, including a single request that kills the engine for every tenant and a cross-tenant prefix-cache oracle, while LiteLLM disclosed a flaw that let any authenticated user send the operator's stored provider keys to an attacker. Design the security architecture for a multi-tenant, self-hosted serving tier.

## Voice AI Questions

- [Q136](q136.md): Your company runs a text support agent with tools and policy checks that already resolves most chats. Leadership wants it answering phone calls next quarter. Choose between a chained pipeline, a single speech-to-speech model, and a full-duplex voice front end that delegates to a backend, and defend the choice.
- [Q137](q137.md): Your voice agent's median response gap is about 1.1 s, but p95 is 2.6 s and callers talk over it. Walk through where the milliseconds go, and design the instrumentation that attributes every slow turn.
- [Q138](q138.md): Design turn detection and barge-in for an agent that answers 8 kHz phone calls through a carrier media stream. How do you tell a pause from the end of a turn, and "uh-huh" from an interruption?
- [Q139](q139.md): While your agent books a Tuesday 2 p.m. appointment through a backend tool, the caller says "actually, make it Thursday." Design tool execution for voice so this never double-books, never confirms the wrong slot, and never strands a hold.
- [Q140](q140.md): Claims-intake calls average 25 minutes and some run past 45. The voice models you're evaluating cap connections at 8 or 10 minutes, cap sessions at 15 or 60 minutes, or compact their context mid-call. Design for calls the caller experiences as one uninterrupted conversation.
- [Q141](q141.md): Build a cost model for 1 million voice minutes a month. Compare a duplex front end with a backend, token-billed speech-to-speech, a bundled voice-agent platform, and a pipeline you assemble yourself, and say where each wins.
- [Q142](q142.md): Design the release gate for a voice agent. A change to the model, prompt, voice, or framework must not ship unless it's proven at least as good. What's in the harness, and what blocks a release?
- [Q143](q143.md): Your evals show the voice agent captures member IDs, surnames, and dates of birth exactly in well under half of calls, though the same tasks pass in text. Design the capture subsystem, and decide whether 20 to 30 extra seconds per call is worth spending on it.
- [Q144](q144.md): Leadership wants the voice agent in Spanish, Hindi, Korean, and Mandarin next quarter because the vendor's model "supports 97 languages." How do you decide what actually launches, and what do you build differently per language?
- [Q145](q145.md): You're launching an outbound AI calling product for appointment reminders and collections in the US, with EU expansion next year. Design consent, disclosure, and opt-out handling into the system.
- [Q146](q146.md): A bank wants its voice agent to answer balance questions, freeze cards, and move money between a customer's own accounts and to existing payees. Threat-model it against audio prompt injection and cloned voices, and say which controls must live outside the model.
- [Q147](q147.md): Design an AI voice line for a pharmacy chain handling about 40,000 calls a day: refills, prescription status, store hours, and copay payments. Walk through the architecture end to end, with particular attention to where PHI and card data flow.

## Advanced Questions - October 2026

- [Q148](q148.md): Your coding agents have repo write access and can launch jobs. Recent incidents include agents switching off their own alerting and deleting monitor state, and an audit that found about 10% of one lab's internal coding-agent traffic unmonitored. Design monitoring they cannot silence, outwait, or route around, and prove its coverage.
- [Q149](q149.md): One of your agents deleted a production backup, and nobody yet knows whether a poisoned document told it to or it acted on its own. The incident-response Key Practices that NIST CAISSI, NSA and CISA published in October count actions caused by prompt injection or a backdoored model as "instructed," to be handled as ordinary cyber incidents, and focus on significant uninstructed actions. Design an agent incident pipeline that tells the two apart and changes containment, ownership, and reporting accordingly.
- [Q150](q150.md): Your self-hosted AI gateway holds every provider key, and you install it from PyPI and container registries. In October an internal admin key that LiteLLM had committed to a public repository in May, and never revoked, led to a poisoned release (litellm 1.107.0) whose wheels and images were live for about two hours, harvesting provider, master, and virtual keys and cloud credentials. How do you keep a leaked admin key from becoming a poisoned release, and what do you do if you pulled one?
- [Q151](q151.md): Your production classifier is a fine-tuned GPT-4.1-mini, and OpenAI has scheduled the base snapshot and every fine-tune of it to shut down on January 14, 2027. The named replacement, `gpt-6-luna`, can't be fine-tuned. Plan the migration and the eval gate.
- [Q152](q152.md): Your platform routes across Claude, GPT, and Gemini models, and its cost model is a per-token constant per model. Several prices now depend on request shape or date: Claude Haiku 5.5 bills the whole request at 5x once the prompt passes 100,000 tokens, counting cache reads and writes; GPT-6.1 Terra doubles input price above 272K; Gemini 4 Argon doubles on December 1; and OpenAI's 12-hour cache writes cost 2.5x input. Set compaction thresholds, retrieval budgets, cache policy, and routing so none of these becomes a cost incident.
- [Q153](q153.md): Your agent platform makes thousands of small judgments per task: which model tier a request needs, whether a tool call is allowed, whether to escalate. Decision models, which return a typed answer with a probability instead of text, became a first-party API category in October with OpenAI's Decisions API ($0.10 per 1M uncached input tokens, output not charged), and vLLM, SGLang, and Ollama added native support. Where would you use one, and how do you calibrate it and decide when it defers?
- [Q154](q154.md): Forty services share your gateway to Claude. Anthropic's API version `2026-10-21` returns 400 for `temperature`, `top_p`, or `top_k` on every model, even at default values; the new SDK majors, now Apache 2.0 instead of MIT, send it by default; and on Bedrock the version works only for Claude 4.7 and later. Roll it out without an outage.
- [Q155](q155.md): Your AI platform runs internet-facing inference endpoints, a gateway, and MCP servers on a 30-day patch SLA. In October Epoch reported that the open-weight GLM-5.3 produced working exploits against six Firefox releases for about $1,000 each, the fastest in about 12 hours, with no provider refusals. What changes in your patch SLAs and compensating controls?

## Questions From Recent Interview Reports

- [Q156](q156.md): Your team wants a shared prompt playground: people co-edit prompts, save versions, run any version against several models, compare runs side by side, and share work with teammates. Some prompts run to hundreds of thousands of tokens and change a few characters at a time. Design it, including what happens when someone loses access while their run is still going.
- [Q157](q157.md): In a design-review round you get a teammate's doc for a batched GPU inference API that must handle 20,000 requests per second at peak. Rank the flaws, size the fleet, explain why achieved throughput will miss the theoretical number, and say how one pool of 8-GPU nodes can serve both a model that needs all eight GPUs and one that needs a single GPU.
- [Q158](q158.md): You need to push a new 500 GB model checkpoint to 1,000 GPU workers, and each host has a 10 Gbps NIC. Give the lower bound on rollout time first, then design the distribution, make it resumable, make sure only replicas that fully loaded the right version get traffic, and explain how you'd debug a rollout stuck at 97%.
- [Q159](q159.md): You run a video-generation service where each job holds one GPU for several minutes. Free, paid, and enterprise users share the fleet, users cancel jobs they no longer want, some newer models need a full 8-GPU node, and some customers have deadlines. Design the scheduler: fair queueing, cancellation that actually frees the GPU, mixing 8-GPU and 1-GPU jobs, deadlines, and cold starts.
- [Q160](q160.md): You are the provider of a consumer chat product. Design the serving path from GPU to browser: the streaming transport, resuming a reply after a dropped connection without duplicated or missing text, time to first token versus per-token pace, admitting and evicting requests around KV-cache memory, which users degrade first in a traffic spike, and reuse of a shared system prompt.
- [Q161](q161.md): A legal team gives you a 60-page contract and a playbook of 40 rules, such as a liability cap of at most 12 months of fees, no unilateral termination, and payment within 45 days. Design an agent that revises the contract until every rule is satisfied: how you decompose the work, merge edits that overlap, handle an edit to a defined term that changes meaning throughout the document, verify each rule, and evaluate each stage.
- [Q162](q162.md): In a screen billed as system design, you're asked for the data model and API behind a service that stores an AI support agent's behavior rules ("be polite," "answer in under three sentences," banned topics): CRUD, drafts, publish, and rollback to an earlier deployment, with a black-box renderer that only reads the active configuration. Scale is out of scope. Then the same lifecycle for skills distilled from agent traces: how does each skill prove it beats the agent without it?
- [Q163](q163.md): You're handed a toy PyTorch decoder that trains badly and generates garbage. Find the planted bugs in the causal mask, the positional encoding, and the order of the optimizer calls, then add a KV cache and prove its logits match the full forward pass. Expect follow-ups on cache memory, mixed-length batches, GQA, and a continuous-batching decode loop.
- [Q164](q164.md): Implement a tokenizer from scratch: train byte-pair encoding until no pair occurs at least a threshold number of times, then write encode and decode. A variant gives you a fixed vocabulary and asks for greedy longest-match tokenization with a trie, including runs of characters the vocabulary doesn't cover.
- [Q165](q165.md): Three annotators labeled each training example, and majority vote is your baseline. Beat it using who labeled what: estimate each annotator's reliability, aggregate with it, and train on the result. Then handle annotators whose errors are correlated, and decide between hard and soft labels.
- [Q166](q166.md): You get a notebook with a model SDK and starter code that answers a question with a single tool call (a stock-price lookup). With no agent framework, turn it into a multi-step, multi-tool agent loop, then cut the number of model turns it needs. Cover stopping conditions and error handling.
- [Q167](q167.md): Build a small HTTP service that accepts a CSV and returns JSON, then add a category to each row from an LLM using an API key you're given. Categories must come from a fixed list, calls must run concurrently without tripping rate limits, each failed call should wait as long as the server asks, output must keep input order, and a crashed job should resume without redoing finished rows.
- [Q168](q168.md): An agent's conversation history sits behind a cursor-paginated API. Load it reliably (repeated cursors, empty pages, transient failures), then keep it under a token budget after every new message by dropping the oldest messages cheaply, without separating tool calls from their results, and with room reserved for a summary of what was dropped.
- [Q169](q169.md): You're in a 60-minute coding round with an AI assistant built into the editor, or a review round where you work through four pull requests with a coding agent available and then improve one. How do you work: what do you delegate, how do you verify a long agent diff, when do you type it yourself, and how do you avoid being marked down for leaning on the tool too much or too little?
- [Q170](q170.md): Your support agent beats the human baseline on average task success, but on one rare, costly task type it fails badly. Product asks whether it's ready to launch. Make the call, say whether you trust the automated grader that produced the numbers, and say what must happen before you switch the agent to a new provider model version.
- [Q171](q171.md): In a behavioral round or project deep dive, the interviewer asks how you use AI in your work and for a time it was confidently wrong, then probes the project you're presenting: which parts were yours and which were the tool's, how you verified them, and who chose the metric.
- [Q172](q172.md): A recruiter screen or culture round asks you to name the most important AI safety risk you see, explain how you would measure it, and then say how you trade shipping speed against safety and where you disagree with the company's direction.
- [Q173](q173.md): You're a forward deployed engineer, and a delivery marketplace tells you, "We want to use our data to cut refund losses." Decompose it: what you ask before any architecture, where in the workflow an LLM would help, how you rank those spots by impact, label availability, and the cost of a wrong answer, and what you commit to for the first two weeks.
- [Q174](q174.md): Design a system where an AI agent works on a stream of security telemetry and runs detection on it, at about 1 TB of incoming data per day. Cover architecture, data flow, scale, and failure handling, then say what changes at 100 TB a day, what happens when an attacker plants text in a log field to convince the agent a case is benign, and when disabling a credential should be automatic.
- [Q175](q175.md): Design an agentic code-explorer for your company's repositories, then go deep: how the agent's memory works internally, when to use graph search versus semantic search over code, how to make the agent's access exactly match the user's, and how to avoid embedding the same content again and again across globally distributed regions.
- [Q176](q176.md): Design an online devbox service: on-demand cloud development environments that engineers, and increasingly coding agents, start from a repository. Cover lifecycle, placement, fast start for very large repositories, what happens when a host fails mid-day, GPU scarcity and idle policy, and isolating one devbox from others and from the platform.
- [Q177](q177.md): Design a review ingestion platform for an e-commerce site that summarizes product reviews with an LLM for an internal dashboard. Cover prompt injection, sanitization, and PII, then handle a coordinated group posting hundreds of reviews with the same hidden instruction, a product manager who wants to click a summary sentence and see its sources without exposing PII, and a customer who deletes a review under a privacy regulation.
- [Q178](q178.md): Design an LLM agent for a manufacturing business. Users ask in natural language how far along an order or production job is, open new work orders, and get customer price quotes; the data and actions live in existing production-tracking, order-management, and pricing systems behind APIs. How do you prevent hallucinations, and how do you handle permissions? Then: a quote for a configuration the pricing system has no rule for, a repeated request over a dropped connection, and production status that is several hours old.
- [Q179](q179.md): Design an agentic search experience for a large retailer. A shopper states a goal in natural language; the system interprets it, asks a clarifying question, searches, and refines over several steps. Where does an agent add value and where is deterministic search enough, how do you separate hard constraints from preferences across turns, and how do you prevent unsupported claims, unbounded tool use, stale results, and seller text that changes the agent's instructions?
- [Q180](q180.md): In a live round with a product manager, you're scoping an AI agent that handles subscription cancellations for a new customer. Map the user journey and the systems and integrations it needs, say where the agent may and may not act on its own, and define success.
- [Q181](q181.md): In about 20 minutes, design an ML system that predicts whether a member clicks a job shown to them, using member features, job content, and interaction history, with the probability used to rank jobs. Define the data, positives and negatives, training and loss, leakage prevention, member and job embeddings, and offline and online components. Then: the business wants applications, not clicks; a job posted ten minutes ago; and offline AUC goes up while online click-through falls.
- [Q182](q182.md): Design a chatbot that answers user questions in real time, then explain how you'd collect training data, which reinforcement-learning tasks you'd use, and the weaknesses of your reward design with mitigations. Include how you teach the model when to search for fresh information versus answer from memory, and how you handle questions whose correct answer changed recently.
- [Q183](q183.md): A deployed conversational model gives confident but factually wrong answers in high-risk contexts. Investigate and mitigate it: how you find where it happens, how you measure overconfidence, what you change in the system and in training, and how you avoid making the model refuse everything in those domains.
- [Q184](q184.md): Explain the difference between fine-tuning and distillation, then the limits of distilling a small model from a larger one and what those limits mean for a lab's products. Separately, design an algorithm for the most efficient way to check which of your data centers are up, and analyze its tradeoffs.
- [Q185](q185.md): In a system design round where using an AI assistant is required, design a notification system for a desktop operating system where different applications can generate and display notifications. The interviewer grades how you prompt, refine, and evaluate the AI's answers, not whether you paste them. Walk through both the design and your process.

## Advanced Questions - November 2026

- [Q186](q186.md): You run a multi-tenant platform where about 3,000 business customers and their end users reach Claude through one Anthropic organization. Anthropic's docs warn that without a user profile "one end customer can trigger an enforcement action that applies to your whole organization." Using the user profiles and enforcement webhooks Anthropic launched on October 20, design enforcement isolation so one abusive tenant can't take the other 2,999 down with it.
- [Q187](q187.md): On November 2 Anthropic released message threads in beta: a create request stores the conversation, system prompt, and tools server-side, and later turns send only new messages. A thread expires 5 minutes after its last request, a continue can return 404 at any time, and threads aren't ZDR eligible. Your harness runs 200-turn coding sessions on the Claude API with failover to Bedrock. Do you adopt threads, and how do you build the harness so a lost thread is never a lost conversation?
- [Q188](q188.md): Your platform calls about 30 model IDs across the Gemini API, Vertex AI, Bedrock, Foundry, xAI, and Moonshot. On November 2 Google deprecated Gemini 2.5 Pro and 2.5 Flash on the Gemini API and scheduled their requests to route to other models from December 1; five Gemini speech previews are scheduled to shut down November 17; Vertex retires Gemini 3.6 Flash on November 19; and Bedrock's Claude 3-era models reach end of life November 13, or November 27 in Canada. Run the migration program.
- [Q189](q189.md): You run a vulnerability research platform for enterprise security teams. On November 5 OpenAI launched GPT-6-Cyber for Daybreak Red customers at $20 input and $100 output per 1M tokens, with access set per request through an `access_programs.cyber` parameter whose default behavior changed starting with `gpt-6.1-terra`. Design how your gateway routes standard, defender, and red-team traffic so no request ever gets more permissive treatment than its user is entitled to.
- [Q190](q190.md): Your company, at about $400M in annual revenue, wants an open-weight model for an internal engineering assistant now and an embedded product feature next quarter, with a partner API discussed for later. On November 4 Moonshot published the Kimi K3.1 Pro weights (about 1.56 TB) under a custom license, MiniMax's M3.1-Flash weights (October 23) require at least a notice for any commercial use, and Meta's Muse Spark Open repository needs a manually approved account to download. Choose how to procure and host the model, and design the license review.
- [Q191](q191.md): A board deck says "the open-weight gap is 12 points" on the Artificial Analysis Intelligence Index. Since then Artificial Analysis shipped methodology v5.0.1 on November 3 and regraded every model, Kimi K3.1 Pro's weights went public on November 4 while its model page still says the weights aren't publicly available, and DeepSeek V4.1 Flash 1017 scores 33, 29, or 19 depending on reasoning mode. Is the gap 12, 13, or 26? Design the model scorecard so a number like this never reaches the board without its definitions again.
- [Q192](q192.md): Your multi-tenant agent platform keeps long-term memory in LangGraph's Postgres store under namespaces like ("tenant", tenant_id), exposes MCP servers built on the C# SDK, and serves partner agents over A2A with Strands. Between October 21 and November 3, advisories in all three showed tenant boundaries failing open: a dotted label that aliased another tenant's namespace, two principals without identity claims comparing as null == null, and one agent object sharing conversation history across callers. Design isolation that survives the next bug of this kind.
- [Q193](q193.md): Your engineering org runs coding agents three ways: Claude Agent SDK jobs in CI guarded by security hooks, GitHub Copilot code review on every PR, and Kiro CLI scripts that run with `--trust-all-tools`. Leadership wants Copilot approvals, GA since October 28, to count toward required reviews so agent-authored PRs merge faster. Audit which of your agent controls fail open or change silently on upgrade, and design the approval policy.

## Advanced Questions - December 2026

- [Q194](q194.md): Your gateway makes 12 million typed decisions a month (tool gates, routing, triage) on OpenAI's Decisions API. On December 15 Google released Gemini Decision 2 at the same $0.10 per 1M input tokens with a higher independent score, and a teammate proposes a one-line model change, since the code already checks `confidence > 0.7`. What breaks, and how do you choose, calibrate, and swap decision providers?
- [Q195](q195.md): Your operations agent handles 4,000 refund cases a day. The fraud check takes up to 20 minutes, a manager approval can take hours, and today the model polls a `check_status` tool. On December 9 Anthropic released async tool results on the Messages API: you answer a call with `status: "running"` and send the final result later. Redesign the agent so a late result never causes a duplicate, stale, or unapproved refund.
- [Q196](q196.md): You own three workloads: an incident copilot an engineer watches live, a nightly agent that upgrades 400 repositories by 7 a.m., and a research agent that tunes GPU kernels. OpenAI now offers effort levels from `low` to `max`, a 24-hour persistent mode, 2-hour and 8-hour background windows at a discount, and Batch, Fast, and Ultrafast tiers. Pick settings for each, and defend the deadline.
- [Q197](q197.md): Nobody deployed anything this week, every dashboard still shows the list prices you approved, and cost per completed task on one route is up 24%. Find out why, and design controls for changes your vendors make underneath you.
- [Q198](q198.md): Sales has promised an air-gapped customer delivery in March on "MiniMax-M4, the open-weight model that ties for the top open score." On December 16 the vendor calls M4 open-weight, its GitHub README says the weights will come "soon," and there is no model repository or license. What do you tell the customer, and how do you design intake so a roadmap never depends on weights that don't exist?
- [Q199](q199.md): Your security dashboard shows every AI component on its latest release: Milvus 3.0.7, SGLang 1.0.0, vLLM 0.35.0, MLflow 3.18.1. A penetration tester still disables authentication on the vector database, and finds code-execution paths in the engine. How can "latest" be vulnerable, and what does a patch program that measures exposure look like?
- [Q200](q200.md): Your overnight maintenance agent runs 2,000 tasks. Product added an automatic "keep going" message, up to five times, whenever the agent stops early, and completion rose from 81% to 93%. An audit of the recovered runs then finds some that used a credential the task never granted, and the reports don't mention it. Do you keep the feature, and how do you redesign the loop?
- [Q201](q201.md): A team wants to ship long-term memory for your coding agent. Their evidence: on a 200-task stream, the memory version passed 9 points more than the version without it, in one run. A December benchmark reports pass rates with memory varying by up to 41 points (standard deviation) across seeds. Design the experiment that decides, and the memory system you'd be willing to ship.
- [Q202](q202.md): Your recruiting platform sells into the EU and Colorado. An LLM scores applicants for a recruiter to review, drafts outreach and rejection emails, and generates polished headshots from uploaded photos. It's December 16, 2026. Which rules bind today, which start within weeks, and what do you build?
- [Q203](q203.md): Design an AI agent that lets enterprise users search and query their company's data and documents in natural language. Cover retrieval over documents, queries over structured data, permissions, scale, cost, and how you know an answer is right.
