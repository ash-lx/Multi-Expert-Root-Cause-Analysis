from __future__ import annotations

import json
from typing import Any

from mercas.config import Settings
from mercas.llm import LLMClient
from mercas.models import ClarificationQA, ClarifyingQuestions, ProblemContext, ProblemInput
from mercas.prompts import format_prompt, load_prompt


REQUIRED_FIELDS = ("time_window", "impact_metric", "context")


def detect_missing_fields(problem_input: ProblemInput) -> list[str]:
    missing: list[str] = []
    for field in REQUIRED_FIELDS:
        value = getattr(problem_input, field, None)
        if value is None or value == "" or value == {}:
            missing.append(field)
    return missing


def _render_structured(problem_input: ProblemInput) -> dict[str, Any]:
    # Keep only non-null user-provided fields (including extras)
    return problem_input.model_dump(exclude_none=True)


def _render_problem_context(problem_input: ProblemInput, clarifications: list[ClarificationQA], missing: list[str]) -> str:
    structured = _render_structured(problem_input)

    lines: list[str] = []
    lines.append("## Problem")
    lines.append(problem_input.problem.strip())

    if structured:
        lines.append("\n## Provided Context (structured)")
        # Compact, but readable
        lines.append(json.dumps(structured, indent=2, ensure_ascii=False))

    if clarifications:
        lines.append("\n## Clarifications (Q/A)")
        for qa in clarifications:
            lines.append(f"- Q: {qa.question}")
            lines.append(f"  A: {qa.answer}")

    if missing:
        lines.append("\n## Missing / Unknown (affects confidence)")
        for m in missing:
            lines.append(f"- {m}")

    return "\n".join(lines).strip() + "\n"


async def generate_clarifying_questions(
    llm: LLMClient,
    problem: str,
    missing_fields: list[str],
    max_questions: int,
) -> list[str]:
    template = load_prompt("intake_questions")
    prompt = format_prompt(
        template,
        problem=problem,
        missing_fields=", ".join(missing_fields) if missing_fields else "none",
        max_questions=max_questions,
    )
    result = await llm.call_structured(prompt, response_model=ClarifyingQuestions, label="intake_questions")
    # Enforce cap in code too
    return [q.strip() for q in result.questions if q.strip()][:max_questions]


async def build_problem_context(
    llm: LLMClient,
    settings: Settings,
    problem_input: ProblemInput,
    *,
    interactive: bool,
    no_clarify: bool,
) -> ProblemContext:
    missing = detect_missing_fields(problem_input)
    clarifications: list[ClarificationQA] = []

    if interactive and (not no_clarify) and missing:
        questions = await generate_clarifying_questions(
            llm,
            problem_input.problem,
            missing,
            settings.max_clarifying_questions,
        )
        for q in questions:
            answer = input(f"\n{q}\n> ").strip()
            if not answer:
                answer = "I don't know"
            clarifications.append(ClarificationQA(question=q, answer=answer))

    normalized_context = _render_problem_context(problem_input, clarifications, missing)

    return ProblemContext(
        raw_problem=problem_input.problem,
        structured_input=_render_structured(problem_input),
        clarifications=clarifications,
        assumptions=[],
        normalized_context=normalized_context,
    )
