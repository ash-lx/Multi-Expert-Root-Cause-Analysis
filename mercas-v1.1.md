# ME-RCAS v1.1 — Vision + MVP Product Spec (Startup Edition)

**System name:** Multi-Expert Root Cause Analysis System (ME-RCAS)  
**Document type:** Source of truth (concept + MVP requirements)  
**Version:** v1.1  
**Last updated:** January 21, 2026  

---

## 0) Why this document exists

`MERCAS.md` captures the *story and concept* of ME-RCAS. Implementation plans (`MERCAS-plan-v0.1.md`, `MERCAS-plan-v0.15.md`) capture *how to build it*.

This document sits in-between:

- It clarifies **what the MVP must do** (inputs/outputs/quality).
- It standardizes terms (**taxonomy**, **track**, **root cause**, **evidence**).
- It makes tradeoffs explicit (what we omit in MVP, and what “good enough” means).

If there is a conflict between docs, treat this file as the **product spec**.

---

## 1) What ME-RCAS is

ME-RCAS is a system that analyzes a complex business problem by:

1. **Decomposing** it into a small set of *analysis taxonomies* (perspectives).
2. Running **parallel expert tracks** (one per taxonomy) to generate hypotheses and evidence gaps.
3. Producing a **ranked** set of root causes and **actionable** recommendations, while explicitly tracking uncertainty, contested claims, and missing evidence.

**Core promise (MVP):** “Think like a small team of sharp consultants—fast—without pretending to know what the input doesn’t contain.”

---

## 2) What ME-RCAS is not (MVP non-goals)

In MVP, ME-RCAS is **not**:

- A truth engine (it will infer; it must label inferences).
- A data science pipeline (it will suggest tests, not run analyses).
- A long-term memory system (no cross-session learning by default).
- A research agent (external web research is optional and off-by-default in MVP).
- A “perfect MECE generator” (it should *strive* for low-overlap taxonomies, not hallucinate exhaustiveness).

---

## 3) Definitions (shared vocabulary)

**Business problem (input):** A situation with symptoms, impact, and constraints; e.g., “Output dropped 25% over 3 months.”

**Taxonomy:** A perspective/dimension of analysis (e.g., Technical, Operational, Financial). A taxonomy has:
- a name,
- a scope/description,
- focus areas (what to inspect),
- suggested frameworks (optional).

**Track:** The full analysis run for a single taxonomy.

**Hypothesis:** A testable explanation within a taxonomy. Hypotheses must be falsifiable *in principle* (by asking for data, running a check, interviewing someone, etc.).

**Root cause (ME-RCAS definition):** A high-leverage explanation that:
- is plausibly causal (not merely correlated),
- connects to multiple symptoms or taxonomies,
- is testable (explicit tests proposed),
- leads to actionable interventions.

**Contributing factor:** Important but not necessarily “root”; may be downstream or a constraint.

**Evidence:** Any support for a claim. In MVP, evidence is typically:
- user-provided facts,
- domain reasoning,
- analogous cases (must be labeled as analogy).

**Assumption:** A statement used because required input is missing.

**Confidence (0.0–1.0):** A measure of evidence strength and completeness, *not* model self-confidence. High confidence requires:
- low critical gaps,
- no major contradictions,
- clear tests and supporting facts.

---

## 4) The ME-RCAS workflow (MVP)

### Step 0 — Intake & clarification (required)

ME-RCAS should attempt to gather missing “decision-critical” context **before** decomposition when feasible.

**Rule:** If essential inputs are missing, ask up to **N** clarifying questions (default N=5). If the user can’t answer, proceed with explicit assumptions.

### Step 1 — L10 decomposition (required)

L10 produces:

- a short **problem summary**,
- **3–4 taxonomies** (default target is 3; allow 4 when needed),
- a brief **reasoning** for why these cover the situation.

**MECE guidance (MVP):**
- Prefer low overlap. Don’t force “collectively exhaustive” if input is thin.
- If overlap is unavoidable, state it and explain how tracks differ.
- Optionally create a “Residual / Unknowns” taxonomy when uncertainty is high.

### Step 2 — Parallel tracks (required)

Run one track per taxonomy, in parallel.

Each track must produce:

- key findings (from available information),
- hypotheses (2–5),
- evidence gaps (what data/questions would validate),
- quick tests/diagnostics (how to confirm/refute).

### Step 3 — Cross-track synthesis (required)

Synthesis must:

- combine track results into a **ranked** list of root causes,
- surface **contested findings** (disagreement or ambiguity),
- list **gaps remaining** and the **next best questions/tests**,
- output **recommendations** mapped to root causes.

---

## 5) “Expert levels” (concept vs MVP)

The original concept describes five evolving levels per track:

- **L1 Domain** → **L2 Framework** → **L3 Investigation** → **L4 Context** → **L5 Macro**

For MVP, we use a reduced structure while preserving the spirit:

### MVP track levels (recommended)

- **L1 Core Analysis:** observations, metrics, initial hypotheses, gaps.
- **L2 Deep Analysis:** structured frameworks, prioritization, contextual factors.
- **L3 Track Synthesis:** consolidate and articulate the track’s best explanation + tests.

### When to re-introduce L3 Investigation (web grounding)

Add external research only when:

- decisions depend on up-to-date market/regulatory facts, or
- users explicitly request citations/benchmarks, or
- repeated analyses show systematic errors from stale knowledge.

---

## 6) Input contract (what users must provide)

### Required (minimum viable)

1. **Problem statement** (what is happening).
2. **Time window** (since when, trend shape).
3. **Impact metric** (what changed and by how much).
4. **Context** (industry, business model, scale).

### Strongly recommended

5. **What “good” looks like** (target state, constraints).
6. **What changed recently** (people/process/tools/suppliers/releases).
7. **Constraints** (budget, time, regulations, tooling, staffing).

### Optional attachments (if available)

- KPIs time series, funnel, churn cohorts
- incident logs, downtime reports
- process maps, SOPs
- customer complaints, call transcripts
- cost breakdowns, lead time breakdowns

### Clarifying questions (standard set)

If the user provides only a vague prompt, ask questions like:

- What changed, and when?
- What segments/lines/products are affected vs unaffected?
- What’s the baseline and variance (is 25% within normal fluctuation)?
- What data exists today (even rough)?
- What constraints prevent obvious fixes?

---

## 7) Output contract (what ME-RCAS must produce)

ME-RCAS returns **structured JSON** (and optionally a human-readable summary).

### RootCauseAnalysis (canonical shape)

```json
{
  "problem_summary": "string",
  "taxonomies": [
    {
      "name": "string",
      "description": "string",
      "focus_areas": ["string"],
      "frameworks": ["string"]
    }
  ],
  "root_causes": [
    {
      "rank": 1,
      "cause": "string",
      "confidence": 0.0,
      "supporting_taxonomies": ["string"],
      "evidence": [
        {
          "claim": "string",
          "type": "observed|assumed|inferred|analogy",
          "support": "string"
        }
      ],
      "tests": [
        {
          "test": "string",
          "expected_signal_if_true": "string",
          "expected_signal_if_false": "string",
          "effort": "low|medium|high"
        }
      ]
    }
  ],
  "recommendations": [
    {
      "priority": "high|medium|low",
      "action": "string",
      "addresses_root_cause_rank": 1,
      "implementation_notes": "string",
      "risks": ["string"]
    }
  ],
  "contested_findings": [
    {
      "topic": "string",
      "why_contested": "string",
      "what_would_resolve": ["string"]
    }
  ],
  "gaps_remaining": ["string"],
  "assumptions": ["string"],
  "analysis_metadata": {
    "mode": "mvp",
    "llm_calls": 0,
    "timestamp": "ISO-8601"
  }
}
```

### Output requirements (MVP quality bar)

- Root causes must be **ranked** and **mapped** to taxonomies.
- Root cause `rank` values must be **unique** and **contiguous** starting at 1.
- Each `supporting_taxonomies[]` entry must match a `taxonomies[].name` value (no dangling taxonomy references).
- Each `recommendations[].addresses_root_cause_rank` must reference an existing root cause `rank`.
- Every root cause must include at least **one test**.
- The system must clearly separate:
  - observed facts,
  - assumptions,
  - inferences.
- If confidence is high, the output must justify why (low gaps, convergent evidence).

---

## 8) Quality gates (hard requirements)

### 8.1 No fake certainty

- If input is thin, the system must *not* invent specifics.
- It must produce: assumptions + gaps + tests, and reduce confidence accordingly.

### 8.2 “MECE” as a goal, not a lie

Taxonomies should minimize overlap. When overlap exists, L10 must:

- explain the overlap,
- define boundaries (“This track covers X; that track covers Y”),
- optionally merge/split and regenerate.

### 8.3 Root cause vs symptom discipline

The final synthesis must avoid listing:

- symptoms as “root causes” (e.g., “output is down”),
- vague labels without mechanism (“lack of alignment” without explaining how it causes the observed outcome).

Every root cause must include a causal mechanism and a test.

### 8.4 Contradiction handling

When tracks disagree, do not average them into mush.

Instead:

- log the disagreement in `contested_findings`,
- propose specific resolution steps.

---

## 9) When to add complexity (after MVP validation)

Add these only when the trigger is real:

- **Web research grounding:** users ask for citations; domains change frequently (regulatory/market).
- **Persistence/memory:** users return with ongoing investigations; need multi-session workflows.
- **Human-in-the-loop gates:** quality must meet consulting-grade; outputs affect high-stakes decisions.
- **Observability & cost tracking:** volume grows; you need debugging and unit economics.

---

## 10) Example (minimal)

**Input**
- “Enterprise customers churn after 8–10 months. Activation is strong, then active usage declines from ~100% to ~40%.”

**Possible taxonomies (illustrative)**
- Product/Technical, Workflow/Change Management, Business Value/ROI, Market/Competitive (3–4 is acceptable).

**Output expectation**
- Not “customers don’t like us,” but testable root causes like:
  - integration/security friction emerges at scale (test: security review completion rate vs churn),
  - value realization not instrumented (test: time-to-first-ROI proxy vs renewal likelihood),
  - workflow fit breaks during team scaling (test: seat expansion events vs DAU/WAU slope).

---

## 11) Notes on research citations

The original article uses bracketed citations (e.g., `[1]`, `[2]`). For this repo:

- Either add a maintained `references.md` / bibliography and link claims to sources,
- or remove numeric citations from product/spec docs to avoid false authority.

MVP requirement: **don’t simulate evidence**. If a claim is not grounded in provided facts, label it as inference and provide a test.

---

## 12) Glossary (quick)

- **MECE:** Mutually Exclusive, Collectively Exhaustive (use as a decomposition heuristic, not a guarantee).
- **Track:** One taxonomy’s parallel analysis path.
- **Gap:** Missing info that materially affects confidence.
- **Test:** A minimal check to validate/refute a hypothesis.
