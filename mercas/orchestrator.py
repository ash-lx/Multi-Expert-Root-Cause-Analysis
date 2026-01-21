from __future__ import annotations

import asyncio
import json
from typing import Sequence

from mercas.config import Settings
from mercas.experts import run_track
from mercas.intake import build_problem_context
from mercas.llm import LLMClient
from mercas.models import (
    AnalysisMetadata,
    Decomposition,
    ProblemContext,
    ProblemInput,
    RootCauseAnalysis,
    TrackResult,
)
from mercas.prompts import format_prompt, load_prompt
from mercas.validate import SoftIssue, hard_validate, soft_validate


async def decompose(llm: LLMClient, problem_context: ProblemContext) -> Decomposition:
    template = load_prompt("l10_decompose")
    prompt = format_prompt(template, problem_context=problem_context.normalized_context)
    return await llm.call_structured(prompt, response_model=Decomposition, label="l10_decompose")


def _format_tracks_for_prompt(track_results: Sequence[TrackResult], *, minimal: bool = False) -> str:
    # Keep this compact: final synthesis needs the track *conclusions*, not every intermediate artifact.
    payload: list[dict[str, object]] = []
    for tr in track_results:
        if minimal:
            payload.append(
                {
                    "taxonomy": tr.taxonomy_name,
                    "best_explanation": tr.l3.best_explanation,
                    "top_hypotheses": tr.l3.top_hypotheses,
                    "confidence": tr.l3.confidence,
                }
            )
            continue
        payload.append(
            {
                "taxonomy": tr.taxonomy_name,
                "best_explanation": tr.l3.best_explanation,
                "top_hypotheses": tr.l3.top_hypotheses,
                "assumptions": tr.l3.assumptions,
                "next_tests": [{"test": t.test, "effort": t.effort} for t in tr.l3.next_tests],
                "confidence": tr.l3.confidence,
                "evidence_gaps": tr.l1.evidence_gaps,
            }
        )
    return json.dumps(payload, indent=2, ensure_ascii=False)


async def synthesize(
    llm: LLMClient,
    problem_context: ProblemContext,
    decomposition: Decomposition,
    track_results: Sequence[TrackResult],
) -> RootCauseAnalysis:
    template = load_prompt("final_synthesis")
    prompt = format_prompt(
        template,
        problem_context=problem_context.normalized_context,
        domain=decomposition.domain.value,
        taxonomies=json.dumps([t.model_dump() for t in decomposition.taxonomies], indent=2, ensure_ascii=False),
        track_results=_format_tracks_for_prompt(track_results),
    )
    # Final synthesis JSON can be large; allocate a larger output budget than per-track calls.
    try:
        return await llm.call_structured(
            prompt,
            response_model=RootCauseAnalysis,
            label="final_synthesis",
            max_tokens=max(5000, llm.settings.max_tokens),
        )
    except ValueError:
        # If the model truncated JSON or overflowed the context window, retry with an even smaller track payload.
        minimal_prompt = format_prompt(
            template,
            problem_context=problem_context.normalized_context,
            domain=decomposition.domain.value,
            taxonomies=json.dumps([t.model_dump() for t in decomposition.taxonomies], indent=2, ensure_ascii=False),
            track_results=_format_tracks_for_prompt(track_results, minimal=True),
        )
        return await llm.call_structured(
            minimal_prompt,
            response_model=RootCauseAnalysis,
            label="final_synthesis_minimal",
            max_tokens=max(5000, llm.settings.max_tokens),
        )


async def repair_analysis(
    llm: LLMClient,
    problem_context: ProblemContext,
    analysis: RootCauseAnalysis,
    issues: list[SoftIssue],
) -> RootCauseAnalysis:
    template = load_prompt("repair_analysis")
    prompt = format_prompt(
        template,
        problem_context=problem_context.normalized_context,
        taxonomy_names=json.dumps([t.name for t in analysis.taxonomies], indent=2, ensure_ascii=False),
        issues="\n".join(f"- [{i.code}] {i.message}" for i in issues),
        analysis_json=analysis.model_dump_json(indent=2),
    )
    return await llm.call_structured(
        prompt,
        response_model=RootCauseAnalysis,
        label="repair_analysis",
        max_tokens=max(5000, llm.settings.max_tokens),
    )


def _finalize_metadata(settings: Settings, llm: LLMClient) -> AnalysisMetadata:
    meta = llm.build_metadata()
    return AnalysisMetadata(mode=settings.mode, llm_calls=meta["llm_calls"], timestamp=meta["timestamp"])


async def analyze(
    settings: Settings,
    problem_input: ProblemInput,
    *,
    interactive: bool = True,
    no_clarify: bool = False,
) -> RootCauseAnalysis:
    llm = LLMClient(settings)

    # Intake
    ctx = await build_problem_context(
        llm,
        settings,
        problem_input,
        interactive=interactive,
        no_clarify=no_clarify,
    )

    # Decompose
    decomposition = await decompose(llm, ctx)

    # Tracks (parallel)
    track_tasks = [
        asyncio.create_task(run_track(llm, ctx.normalized_context, taxonomy), name=f"track:{taxonomy.name}")
        for taxonomy in decomposition.taxonomies
    ]
    done, pending = await asyncio.wait(track_tasks, return_when=asyncio.FIRST_EXCEPTION)
    failed = [t for t in done if t.exception() is not None]
    if failed:
        for t in pending:
            t.cancel()
        await asyncio.gather(*pending, return_exceptions=True)
        names = ", ".join(t.get_name() for t in failed)
        raise RuntimeError(f"Track(s) failed: {names}") from failed[0].exception()

    track_results = [t.result() for t in track_tasks]

    # Synthesis
    analysis = await synthesize(llm, ctx, decomposition, track_results)

    # Enforce taxonomy list from decomposition (source of truth)
    analysis.taxonomies = decomposition.taxonomies
    analysis.analysis_metadata = _finalize_metadata(settings, llm)

    # Hard validation
    hard_validate(analysis)

    # Soft validation + single repair pass
    issues = soft_validate(analysis)
    if issues:
        repaired = await repair_analysis(llm, ctx, analysis, issues)
        repaired.taxonomies = decomposition.taxonomies
        repaired.analysis_metadata = _finalize_metadata(settings, llm)
        hard_validate(repaired)
        return repaired

    return analysis
