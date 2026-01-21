# ME-RCAS MVP Implementation Plan v1.0 (Startup Edition)

**Base spec (source of truth):** `mercas-v1.1.md`  
**Audience:** engineering (build-ready) + product (scope/quality)  
**Goal:** ship a usable MVP quickly without “fake certainty”

---

## 1) MVP goal, scope, and success criteria

### 1.1 Goal (what we are building)

Build a CLI-driven ME-RCAS MVP that:

1. **Intakes** a business problem (+ optional context), asks up to **N clarifying questions** when needed.
2. **Decomposes** the problem into **3–4 taxonomies** (target 3; allow 4 when necessary).
3. Runs **parallel tracks** (one per taxonomy) with **3 levels** (L1/L2/L3).
4. Produces a **structured JSON RootCauseAnalysis** matching the contract in `mercas-v1.1.md`.
5. Enforces MVP **quality gates**: no invented specifics, explicit assumptions, every root cause has tests, contested findings are preserved.

### 1.2 Non-goals (explicit MVP omissions)

Per `mercas-v1.1.md`:

- No cross-session memory / learning.
- No required web research / citations (optional later).
- No database / multi-user / SaaS.
- No LangGraph / orchestration frameworks (plain Python orchestration is enough).

### 1.3 Success criteria (MVP)

We consider MVP “done” when:

- Runs end-to-end in < 2 minutes for typical inputs.
- Produces valid JSON for 10+ real analyses.
- Outputs are judged “actionable” by at least 3 target users (consultant/operator/founder).
- Meets quality gates:
  - root causes include tests,
  - assumptions and gaps are explicit,
  - confidence correlates with evidence completeness (not vibe).

---

## 2) High-level architecture (minimal but robust)

### 2.1 Components

- **CLI / IO layer**
  - accepts problem input (string) or JSON file
  - optional interactive Q&A for clarifications
  - writes `last_analysis.json` + prints readable summary

- **Intake module**
  - detects missing “decision-critical” context
  - generates clarifying questions (LLM-assisted) + captures answers
  - composes a normalized **ProblemContext** for downstream agents

- **L10 Decomposition**
  - produces **Decomposition**: domain + summary + 3–4 taxonomies
  - includes overlap-aware boundaries (MECE-as-goal)

- **Expert track runner (parallel)**
  - L1 Core Analysis → L2 Deep Analysis → L3 Track Synthesis
  - returns per-track structured outputs + track-level assumptions/gaps/tests

- **Final Synthesis**
  - produces **RootCauseAnalysis** JSON (canonical contract)
  - ranks root causes, maps to taxonomies, includes tests + evidence typing

- **Validation + repair loop**
  - validates required invariants (schema + quality gates)
  - if violations occur, runs a **repair pass** (cheap, targeted) rather than silently shipping garbage

### 2.2 Data flow

1. Input → Intake (clarify) → `problem_context`
2. `problem_context` → L10 → `decomposition`
3. `decomposition.taxonomies` → run tracks in parallel → `track_results[]`
4. `problem_context + decomposition + track_results` → Final Synthesis → `analysis`
5. Validate → (optional repair) → output JSON + summary

---

## 3) Tech stack (startup pragmatic)

### 3.1 Language / runtime

- Python 3.11+ (asyncio + typing maturity)

### 3.2 Dependencies (minimal set)

- `litellm>=1.80.8` — provider abstraction + fallbacks + caching (**Gemini 3 Flash support**)
- `instructor` — structured outputs (Pydantic-first)
- `pydantic>=2` — data validation
- `python-dotenv` — local `.env`
- `diskcache` — required for LiteLLM disk caching (`Cache(type="disk", ...)`)

Optional (developer ergonomics):
- `rich` for better CLI output (not required)
- `pytest` for a minimal test suite (recommended)

### 3.3 Why not frameworks (for MVP)

We do not need LangGraph/LangChain complexity for:
- 1 decomposition call
- 3–4 tracks × 3 levels
- 1 final synthesis

Plain Python orchestration is easier to debug and modify quickly.

---

## 4) Repo + project structure (implementation-ready)

Create:

```
mercas/
├── __init__.py
├── main.py                 # CLI entry point
├── config.py               # settings + defaults
├── models.py               # Pydantic models (canonical contract)
├── llm.py                  # LiteLLM + Instructor wrapper (retries, caching)
├── intake.py               # clarification detection + Q&A
├── prompts.py              # prompt loader + formatting helpers
├── experts.py              # L1/L2/L3 track implementations
├── orchestrator.py         # end-to-end pipeline
├── validate.py             # quality gates + repair triggers
└── prompts/
    ├── intake_questions.txt
    ├── l10_decompose.txt
    ├── l1_core.txt
    ├── l2_deep.txt
    ├── l3_synthesis.txt
    ├── final_synthesis.txt
    └── repair_analysis.txt
examples/
├── manufacturing_min.json
├── saas_churn_min.json
├── vague_problem_partial.json
└── vague_problem_min.json
.env.example
requirements.txt
README.md
```

Notes:
- Keep prompts as files to iterate quickly without code churn.
- Keep models in one place (`models.py`) so schema drift is obvious.

---

## 5) Data models (align strictly to `mercas-v1.1.md`)

### 5.1 Key design decision

The **final output schema** should *match the spec exactly* (or be a strict superset).
This prevents “MVP drift” where the system outputs something pretty but unusable.

### 5.2 Model set (minimum)

Implement Pydantic models:

- `ProblemInput` (raw CLI/file input normalization)
- `ProblemContext` (normalized problem + structured context + clarifications)
- `ProblemDomain` enum
- `Taxonomy`
- `Decomposition`
- `L1CoreAnalysis`
- `L2DeepAnalysis`
- `L3TrackSynthesis`
- `PrioritizedHypothesis` (used in L2)
- `TrackResult` (taxonomy + L1/L2/L3 bundle)
- `EvidenceItem` (`type`: observed|assumed|inferred|analogy)
- `TestProposal` (`effort`: low|medium|high)
- `RootCause`
- `Recommendation`
- `ContestedFinding`
- `RootCauseAnalysis`

Implementation nuance:
- Use `Field(min_length=...)` where the spec requires at least one item.
- Make `analysis_metadata.timestamp` generated in code (ISO-8601).
- Keep `analysis_metadata.llm_calls` incremented centrally in `llm.py`.

### 5.3 Minimal intermediate schemas (to prevent drift)

These intermediate models exist to keep the pipeline stable and reduce “free-form” outputs.

- `ProblemContext`
  - `raw_problem: str`
  - `structured_input: dict = {}`
  - `clarifications: list[dict] = []` (question/answer)
  - `assumptions: list[str] = []`
  - `normalized_context: str` (rendered string passed to prompts)

- `L1CoreAnalysis`
  - `key_findings: list[str]`
  - `initial_hypotheses: list[str]`
  - `evidence_gaps: list[str]`
  - `metrics_identified: list[str]`

- `PrioritizedHypothesis` (used inside L2)
  - `hypothesis: str`
  - `likelihood: high|medium|low`
  - `impact: high|medium|low`
  - `evidence_strength: strong|moderate|weak`
  - `tests: list[TestProposal] = []`

- `L2DeepAnalysis`
  - `framework_analysis: str`
  - `contextual_factors: list[str]`
  - `prioritized_hypotheses: list[PrioritizedHypothesis]`
  - `risk_factors: list[str]`

- `L3TrackSynthesis`
  - `best_explanation: str`
  - `top_hypotheses: list[str]`
  - `assumptions: list[str] = []`
  - `next_tests: list[TestProposal]`
  - `confidence: float`

- `TrackResult`
  - `taxonomy_name: str`
  - `taxonomy: Taxonomy`
  - `l1: L1CoreAnalysis`
  - `l2: L2DeepAnalysis`
  - `l3: L3TrackSynthesis`

---

## 6) Prompting strategy (avoid fake certainty, force testability)

### 6.1 Prompt principles

- **Separation of epistemic types:** require labeling of observed vs assumed vs inferred vs analogy.
- **Test-first thinking:** every hypothesis and root cause must have at least one validation test.
- **No invented specifics:** if not in input, mark as assumption or list as gap.
- **Bounded scope per taxonomy:** to reduce overlap.

### 6.1.1 Prompt templating (MVP)

Use simple Python string templates with `str.format(**kwargs)` (or `format_map`) and a single shared helper:

- Prompts use `{var_name}` placeholders only.
- No Jinja2 for MVP.
- Escape literal braces in prompt files (`{{` / `}}`) to avoid accidental formatting.

This keeps prompting consistent and avoids later refactors.

### 6.2 L10 decomposition prompt (3–4 taxonomies)

Key instructions:
- target 3; allow 4 if the problem spans product/process/people/market etc.
- explicitly define boundaries between taxonomies (what goes where).
- produce 3–5 focus areas and 2–3 frameworks per taxonomy.
- include a short overlap check:
  - “List potential overlaps and how you resolved them.”

### 6.3 L1/L2/L3 prompts (track)

L1 Core:
- key findings (based on provided context)
- 2–5 hypotheses, each with:
  - mechanism (why it could cause symptoms)
  - evidence required
  - quick test
- evidence gaps + metrics to inspect

L2 Deep:
- apply frameworks (lightweight; don’t “fill out templates” mechanically)
- prioritize hypotheses (likelihood/impact/evidence strength)
- contextual factors (industry/org/regulatory) *only if relevant*
- add/upgrade tests (make them more discriminative)

L3 Track Synthesis:
- produce the track’s best explanation + 2–4 strongest hypotheses
- list assumptions explicitly
- list the most valuable next tests

### 6.4 Final synthesis prompt

Must output `RootCauseAnalysis` with:
- ranked root causes
- evidence typed per claim
- tests per root cause
- recommendations mapped to root cause ranks
- contested findings + resolution steps
- gaps + assumptions

Important: explicitly instruct the model that “root cause” ≠ symptom, and it must state causal mechanism.

---

## 7) LLM wrapper (where MVPs usually break)

### 7.1 Requirements

`llm.py` must provide:

- `call_structured(prompt, response_model, ...)`
- `call_text(prompt, ...)`
- provider config (env-based)
- retries:
  - transient API failures
  - invalid JSON / schema mismatch (instructor errors)
- optional concurrency limit (semaphore) to prevent rate-limit cascades
- disk cache directory configurable (`MERCAS_CACHE_DIR`)

### 7.1.1 Provider and model (this MVP)

- **Provider:** Google AI Studio / Gemini via LiteLLM (`gemini/` prefix)
- **Model:** `gemini/gemini-3-flash-preview`
- **Auth:** `GEMINI_API_KEY` in environment (local `.env`, not committed)

Optional future fallbacks (not required for MVP):
- `gpt-4o` or another provider via LiteLLM, only if you add the corresponding API key.

### 7.1.2 Environment variables (MVP)

Required:
- `GEMINI_API_KEY`

Recommended defaults:
- `MERCAS_MODEL=gemini/gemini-3-flash-preview`
- `MERCAS_REASONING_EFFORT=low` (see 7.4)
- `MERCAS_TEMPERATURE=1.0` (Gemini 3 recommendation; avoid < 1.0 unless you’ve validated it)
- `MERCAS_MAX_TOKENS=2000` (per-call; final synthesis/repair uses `max(5000, MERCAS_MAX_TOKENS)` to avoid truncated JSON)
- `MERCAS_CACHE_DIR=.cache/llm`
- `MERCAS_CONCURRENCY=4` (LLM call semaphore)
- `MERCAS_RPM_LIMIT=10` (safe default; depends on tier/model; preview models may be lower)
- `MERCAS_MAX_CLARIFYING_QUESTIONS=5`
- `MERCAS_TIMEOUT_S=120` (per-call hard timeout; retries apply)

### 7.2 Retry strategy (practical)

For structured outputs:

1. Attempt structured call.
2. If schema parse fails:
   - run a targeted “repair” prompt *with the raw output* asking to return valid JSON for the schema.
3. If still failing after 2–3 attempts:
   - surface the error to user + write diagnostics to `last_error.txt` (don’t silently proceed).

### 7.2.1 Rate limiting strategy (Gemini-friendly)

Gemini rate limits vary by tier and preview models can be more restrictive.
Implement a simple **global RPM limiter** in `llm.py`:

- Env: `MERCAS_RPM_LIMIT` (default 10)
- Implementation: sliding window (timestamps deque)
- Behavior: before any API call, wait until making the call will not exceed RPM.

This makes “parallel tracks” safe: `asyncio.gather` can still be used, but calls are queued to respect RPM.

### 7.2.2 Gemini + structured output realism

Risk: Gemini (via LiteLLM) + Instructor can occasionally produce schema/format drift depending on provider behavior and “thinking” verbosity.

MVP mitigation (do both):

- **Primary path:** Instructor structured output.
- **Fallback path:** prompt for **JSON-only** output and parse with Pydantic.
  - If JSON parse fails, run the same “repair” pass to coerce valid JSON.

This ensures we aren’t blocked by tool-calling quirks while still keeping schemas strict.

### 7.3 Cost controls (without premature optimization)

- Keep prompts compact; avoid repeating large static prefixes across all calls.
- Add caching only at the wrapper layer; don’t bake caching assumptions into prompt design.

### 7.3.1 Disk cache strategy (MVP)

Use LiteLLM’s built-in disk cache:

- Configure once: `litellm.cache = Cache(type="disk", disk_cache_dir=MERCAS_CACHE_DIR)`
- Enable per call: `caching=True`
- Cache key: LiteLLM’s default exact-match key (effectively includes model + messages + core params like temperature/max_tokens).
- TTL/invalidation: none for MVP (delete cache dir to reset).

### 7.4 Gemini “thinking” controls (pragmatic defaults)

Gemini 3 includes “thinking level” behavior that can’t be fully disabled.

MVP default:
- set `reasoning_effort="low"` unless the user opts in to deeper reasoning (LiteLLM maps this to Gemini 3 thinking level).

Expose env overrides:
- `MERCAS_REASONING_EFFORT=low|medium|high|minimal` (default: `low`)
- `MERCAS_TEMPERATURE` (default: `1.0`)
- `MERCAS_RPM_LIMIT` (default: `10`)

Implementation note:
- Pass `reasoning_effort` via LiteLLM call params.
- If the provider/LiteLLM version rejects the param at runtime, retry once without `reasoning_effort` (don’t fail the whole run).

---

## 8) Intake & clarification (MVP-critical)

### 8.1 Why this matters

Most “bad” RCA outputs come from missing context. An MVP must either:
- ask for missing context, or
- proceed with explicit assumptions + low confidence + clear tests.

### 8.2 Implementation approach

Implement a lightweight intake flow:

1. Parse input:
   - if JSON input provided, treat keys as structured context
   - else treat as unstructured problem string
2. Detect missing critical fields (time window, impact metric, context).
3. If missing, ask up to `MAX_CLARIFYING_QUESTIONS` (default 5):
   - questions generated by a small LLM call using `prompts/intake_questions.txt`
4. Build a normalized `problem_context` string that contains:
   - original problem
   - Q/A pairs
   - any provided attachments summarized (if included)

CLI UX:
- interactive mode default if stdin is TTY
- non-interactive: allow `--no-clarify` to skip questions

---

## 9) Validation & quality gates (enforced in code)

### 9.1 “Hard” validation (must pass)

Implement programmatic checks in `validate.py`:

- `taxonomies` length is 3–4 and taxonomy names are unique
- `root_causes` non-empty
- each `RootCause` has:
  - `rank` values are unique and contiguous (1..N)
  - `confidence` within [0,1]
  - `supporting_taxonomies` non-empty and all entries exist in `taxonomies[].name`
  - `evidence` non-empty and each evidence has a valid `type`
  - `tests` non-empty
- each `Recommendation.addresses_root_cause_rank` maps to a valid root cause `rank`
- `assumptions` exists (even empty) and is consistent with evidence typing
- `analysis_metadata.timestamp` exists

### 9.2 “Soft” validation (repairable)

If soft checks fail, run one repair call via `prompts/repair_analysis.txt`:

- root cause looks like symptom (heuristics first, model check only if triggered)
- confidence too high given many gaps/assumptions
- taxonomies overlap badly (L10 boundaries missing)

Concrete heuristics (MVP):

- **Symptom echo:** flag a root cause if token/phrase overlap with `problem_summary` is high (e.g., Jaccard overlap > 0.7 after stopword removal), or if it contains near-synonyms of the symptom (“output is down”, “churn is happening”, “sales dropped”) without a causal mechanism.
- **No mechanism marker:** flag if the cause statement lacks causal structure indicators (e.g., “due to / because / caused by / driven by / leads to / results from”) *and* is very short (e.g., < 8–10 words).
- **Noun label:** flag if the cause is mostly nouns/adjectives with no causal relationship (e.g., “poor alignment”, “bad marketing”, “process issues”) unless the evidence/tests make the mechanism explicit.

Model check (only when flagged):
- Ask a small “classifier” prompt: “Is this a symptom, contributing factor, or root cause with mechanism? If not root cause, rewrite as root cause with mechanism.”

Repair philosophy:
- don’t add more agent levels
- run a single targeted correction step, then re-validate

---

## 10) Orchestrator (implementation details)

### 10.1 Orchestrator functions

In `orchestrator.py`:

- `build_problem_context(input, answers) -> str`
- `decompose(problem_context) -> Decomposition`
- `run_track(problem_context, taxonomy) -> TrackResult`
- `synthesize(problem_context, decomposition, tracks) -> RootCauseAnalysis`
- `analyze(input, interactive=True) -> RootCauseAnalysis`

### 10.2 Parallelism

- Use `asyncio.gather` for tracks.
- Use a semaphore in `llm.py` to avoid over-parallelizing and hitting rate limits.

### 10.3 Determinism (helpful for debugging)

Expose:
- `MERCAS_TEMPERATURE` (default 1.0 for Gemini 3)
- `MERCAS_MAX_TOKENS`
- `MERCAS_SEED` (if provider supports)

### 10.4 Failure handling (explicit MVP behavior)

To keep the output contract strict and avoid “partial truth” artifacts:

- If **any** required stage fails after retries (intake, decomposition, any track, final synthesis, or repair), the MVP **aborts the run**:
  - exit non-zero
  - write `last_error.txt` diagnostics
  - do **not** emit a partial `RootCauseAnalysis` JSON

If/when partial outputs are needed, we will extend the schema (e.g., `analysis_metadata.failed_tracks`) intentionally rather than ad-hoc.

---

## 11) CLI design (fast iteration)

`main.py` supports:

- `python -m mercas "problem text..."`
- `python -m mercas --input examples/saas_churn_min.json`
- `python -m mercas --no-clarify`
- `python -m mercas --output last_analysis.json`
- `python -m mercas --pretty` (optional human readable)

Always write:
- `last_analysis.json` (or specified path)
- optionally `last_run.log` (debug mode)

---

## 12) Testing & evaluation (MVP-grade, not enterprise)

### 12.1 Minimal automated tests (recommended)

Add `pytest` tests that do **not** call LLMs:

- schema validation: can we instantiate models with sample payloads?
- validator tests: invalid outputs are caught (missing tests, bad confidence, mapping errors)

### 12.2 Golden examples (manual review loop)

Create 4 example inputs:

1. `manufacturing_min.json` — enough context to produce decent hypotheses.
2. `saas_churn_min.json` — aligns to the concept narrative.
3. `vague_problem_min.json` — forces clarification flow.
4. `vague_problem_partial.json` — tests “proceed with assumptions” after partial context.

Manual evaluation checklist (per run):
- Are root causes distinguishable from symptoms?
- Are tests specific and discriminative?
- Are assumptions explicit and plausible?
- Do recommendations map cleanly to root causes?

---

## 13) Risks and mitigations (predictable failures)

### 13.1 Structured output brittleness
**Risk:** instructor/schema failures slow iteration.  
**Mitigation:** centralized retry + repair; keep schemas stable and prompts explicit.

### 13.2 “Generic consultant speak”
**Risk:** outputs become vague.  
**Mitigation:** prompts require metrics, tests, and evidence typing; validators reject empty fluff (min lengths).

### 13.3 Taxonomy overlap (“MECE theater”)
**Risk:** taxonomies overlap heavily, tracks repeat themselves.  
**Mitigation:** require L10 boundaries + overlap notes; soft validator flags severe overlap.

### 13.4 Overconfidence
**Risk:** high confidence without data.  
**Mitigation:** confidence rules in prompt + repair pass when gaps/assumptions are high.

### 13.5 Rate limits / timeouts
**Risk:** parallel calls fail intermittently.  
**Mitigation:** semaphore + global RPM limiter + retries + per-call timeout (`MERCAS_TIMEOUT_S`); MVP aborts on unrecoverable failures (no partial JSON).

### 13.6 Context window bloat
**Risk:** track outputs get too long and degrade synthesis quality.  
**Mitigation:** enforce bounded lengths in prompts (bullets, max items) and cap text fields.

---

## 14) Milestones (3–5 day MVP)

### Day 1 — Skeleton + models + prompts
- Create repo structure
- Implement Pydantic models for Decomposition + RootCauseAnalysis
- Add prompt files (first pass)

### Day 2 — LLM wrapper + intake flow
- Implement `llm.py` (structured calls, retries, cache dir)
- Implement `intake.py` (missing fields detection + Q generation)

### Day 3 — Orchestrator + tracks + synthesis
- Implement L10 decomposition call
- Implement track runner (L1/L2/L3)
- Implement final synthesis
- Output JSON + readable summary

### Day 4 — Validation + repair + examples
- Implement validators (hard + soft)
- Add one repair prompt pass
- Add example inputs + README

### Day 5 — Iterate on quality (real problems)
- Run 10+ real analyses
- Adjust prompts + validators to reduce generic output
- Document known failure modes + next steps

---

## 15) Deferred enhancements (only when triggered)

Add only when there is a real need:

- Web research grounding (Tavily / etc.) for fast-changing domains.
- Persistence (SQLite/Postgres) for multi-session investigations.
- API server (FastAPI) once there’s a user workflow needing it.
- Observability (LangSmith/OpenTelemetry) when debugging cost/time quality at scale.

---

## 16) Implementation checklist (quick)

- [ ] Create `mercas/` package + prompts folder
- [ ] Implement models matching `mercas-v1.1.md`
- [ ] Implement LiteLLM + Instructor wrapper with retries + caching
- [ ] Implement intake clarifying questions flow
- [ ] Implement L10 decomposition (3–4 taxonomies)
- [ ] Implement parallel track runner (L1/L2/L3)
- [ ] Implement final synthesis to `RootCauseAnalysis`
- [ ] Implement validators + repair pass
- [ ] Add examples + README + (optional) pytest schema tests
