from __future__ import annotations

import argparse
import asyncio
import json
import sys
import os
import traceback
from pathlib import Path

from dotenv import load_dotenv

from mercas.config import Settings
from mercas.models import ProblemInput
from mercas.orchestrator import analyze


def _load_input(path: str) -> ProblemInput:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(data, dict) and "problem" in data:
        return ProblemInput.model_validate(data)
    raise ValueError("Input JSON must be an object with at least a 'problem' field.")


def _print_pretty(result) -> None:
    print("\n" + "=" * 72)
    print("ME-RCAS ANALYSIS RESULTS")
    print("=" * 72)
    print(f"\nProblem Summary:\n{result.problem_summary}")
    print("\nRoot Causes (Ranked):")
    for rc in result.root_causes:
        print(f"\n  #{rc.rank}: {rc.cause}")
        print(f"     Confidence: {rc.confidence:.0%}")
        print(f"     Supported by: {', '.join(rc.supporting_taxonomies)}")
        if rc.tests:
            t = rc.tests[0]
            print(f"     Test (example): {t.test} [{t.effort}]")

    print("\nRecommendations:")
    for rec in result.recommendations:
        print(f"\n  [{rec.priority.upper()}] {rec.action}")
        print(f"   Addresses root cause #{rec.addresses_root_cause_rank}")
        if rec.implementation_notes:
            print(f"   Notes: {rec.implementation_notes[:160]}")

    if result.gaps_remaining:
        print("\nGaps Remaining:")
        for g in result.gaps_remaining[:10]:
            print(f"  - {g}")

    print("\nMetadata:")
    print(f"  LLM calls: {result.analysis_metadata.llm_calls}")
    print(f"  Timestamp: {result.analysis_metadata.timestamp}")
    print("=" * 72)


def main(argv: list[str] | None = None) -> int:
    load_dotenv(dotenv_path=os.path.join(os.getcwd(), ".env"))
    # Back-compat: accept alternate env var names and map to LiteLLM's expected key.
    if not os.getenv("GEMINI_API_KEY"):
        alt = os.getenv("GOOGLE_AI_STUDIO_API_KEY") or os.getenv("GOOGLE_API_KEY")
        if alt:
            os.environ["GEMINI_API_KEY"] = alt

    parser = argparse.ArgumentParser(prog="mercas", description="ME-RCAS MVP (CLI)")
    parser.add_argument("problem", nargs="*", help="Problem statement (if no --input)")
    parser.add_argument("--input", help="Path to JSON input file")
    parser.add_argument("--output", default="last_analysis.json", help="Output JSON file path")
    parser.add_argument("--no-clarify", action="store_true", help="Skip clarifying questions")
    parser.add_argument("--pretty", action="store_true", help="Print human-readable summary")

    args = parser.parse_args(argv)

    try:
        settings = Settings()
        if args.input:
            problem_input = _load_input(args.input)
        else:
            problem = " ".join(args.problem).strip()
            if not problem:
                raise ValueError("Provide a problem string or --input JSON.")
            problem_input = ProblemInput(problem=problem)

        interactive = sys.stdin.isatty()
        result = asyncio.run(analyze(settings, problem_input, interactive=interactive, no_clarify=args.no_clarify))

        Path(args.output).write_text(result.model_dump_json(indent=2), encoding="utf-8")
        if args.pretty:
            _print_pretty(result)
        print(f"\nSaved: {args.output}")
        return 0
    except Exception as e:
        Path("last_error.txt").write_text(traceback.format_exc(), encoding="utf-8")
        print(f"Error: {e}", file=sys.stderr)
        print("Wrote diagnostics to last_error.txt", file=sys.stderr)
        return 1
