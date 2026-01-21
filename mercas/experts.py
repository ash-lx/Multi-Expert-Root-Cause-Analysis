from __future__ import annotations

from mercas.llm import LLMClient
from mercas.models import L1CoreAnalysis, L2DeepAnalysis, L3TrackSynthesis, Taxonomy, TrackResult
from mercas.prompts import format_prompt, load_prompt


def _format_l2_hypotheses_compact(l2: L2DeepAnalysis, *, max_items: int = 6) -> str:
    lines: list[str] = []
    for hyp in l2.prioritized_hypotheses[:max(1, max_items)]:
        lines.append(
            f"- {hyp.hypothesis} (likelihood={hyp.likelihood}, impact={hyp.impact}, evidence={hyp.evidence_strength})"
        )
        if hyp.tests:
            t = hyp.tests[0]
            lines.append(f"  - test: {t.test} (effort={t.effort})")
    return "\n".join(lines) if lines else "- (none)"


async def run_l1(llm: LLMClient, problem_context: str, taxonomy: Taxonomy) -> L1CoreAnalysis:
    template = load_prompt("l1_core")
    prompt = format_prompt(
        template,
        problem_context=problem_context,
        taxonomy_name=taxonomy.name,
        taxonomy_description=taxonomy.description,
        focus_areas="\n".join(f"- {fa}" for fa in taxonomy.focus_areas),
    )
    return await llm.call_structured(prompt, response_model=L1CoreAnalysis, label=f"l1_core/{taxonomy.name}")


async def run_l2(
    llm: LLMClient,
    problem_context: str,
    taxonomy: Taxonomy,
    l1: L1CoreAnalysis,
) -> L2DeepAnalysis:
    template = load_prompt("l2_deep")
    prompt = format_prompt(
        template,
        problem_context=problem_context,
        taxonomy_name=taxonomy.name,
        taxonomy_description=taxonomy.description,
        frameworks=", ".join(taxonomy.frameworks),
        l1_findings="\n".join(f"- {f}" for f in l1.key_findings),
        l1_hypotheses="\n".join(f"- {h}" for h in l1.initial_hypotheses),
        l1_gaps="\n".join(f"- {g}" for g in l1.evidence_gaps),
        l1_metrics="\n".join(f"- {m}" for m in l1.metrics_identified),
    )
    return await llm.call_structured(prompt, response_model=L2DeepAnalysis, label=f"l2_deep/{taxonomy.name}")


async def run_l3(
    llm: LLMClient,
    problem_context: str,
    taxonomy: Taxonomy,
    l1: L1CoreAnalysis,
    l2: L2DeepAnalysis,
) -> L3TrackSynthesis:
    template = load_prompt("l3_synthesis")
    prompt = format_prompt(
        template,
        problem_context=problem_context,
        taxonomy_name=taxonomy.name,
        taxonomy_description=taxonomy.description,
        l1_findings="\n".join(f"- {f}" for f in l1.key_findings),
        l1_hypotheses="\n".join(f"- {h}" for h in l1.initial_hypotheses),
        l1_gaps="\n".join(f"- {g}" for g in l1.evidence_gaps),
        l2_framework_analysis=l2.framework_analysis,
        l2_prioritized_hypotheses=_format_l2_hypotheses_compact(l2),
        l2_contextual_factors="\n".join(f"- {c}" for c in l2.contextual_factors),
        l2_risk_factors="\n".join(f"- {r}" for r in l2.risk_factors),
    )
    return await llm.call_structured(prompt, response_model=L3TrackSynthesis, label=f"l3_synthesis/{taxonomy.name}")


async def run_track(llm: LLMClient, problem_context: str, taxonomy: Taxonomy) -> TrackResult:
    l1 = await run_l1(llm, problem_context, taxonomy)
    l2 = await run_l2(llm, problem_context, taxonomy, l1)
    l3 = await run_l3(llm, problem_context, taxonomy, l1, l2)
    return TrackResult(taxonomy_name=taxonomy.name, taxonomy=taxonomy, l1=l1, l2=l2, l3=l3)
