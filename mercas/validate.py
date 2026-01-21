from __future__ import annotations

import re
from dataclasses import dataclass

from mercas.models import RootCauseAnalysis


STOPWORDS = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "at",
    "be",
    "but",
    "by",
    "for",
    "from",
    "has",
    "have",
    "had",
    "i",
    "if",
    "in",
    "into",
    "is",
    "it",
    "its",
    "of",
    "on",
    "or",
    "our",
    "that",
    "the",
    "their",
    "then",
    "there",
    "these",
    "this",
    "to",
    "was",
    "were",
    "we",
    "with",
    "you",
    "your",
}


MECHANISM_MARKERS = (
    "because",
    "due to",
    "caused by",
    "driven by",
    "leads to",
    "results from",
    "stems from",
    "stemming from",
)


VAGUE_TERMS = {
    "issues",
    "problem",
    "problems",
    "alignment",
    "inefficiency",
    "inefficient",
    "weak",
    "poor",
    "bad",
    "suboptimal",
    "lack",
    "lacking",
}


def _tokenize(text: str) -> set[str]:
    tokens = re.findall(r"[a-zA-Z0-9]+", text.lower())
    return {t for t in tokens if t not in STOPWORDS and len(t) >= 3}


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a and not b:
        return 1.0
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def hard_validate(analysis: RootCauseAnalysis) -> None:
    errors: list[str] = []

    taxonomy_names = [t.name for t in analysis.taxonomies]
    if len(analysis.taxonomies) < 3 or len(analysis.taxonomies) > 4:
        errors.append("taxonomies must have length 3–4")
    if len(set(taxonomy_names)) != len(taxonomy_names):
        errors.append("taxonomy names must be unique")

    if not analysis.root_causes:
        errors.append("root_causes must be non-empty")
    else:
        ranks = sorted(rc.rank for rc in analysis.root_causes)
        expected = list(range(1, len(ranks) + 1))
        if ranks != expected:
            errors.append("root_causes ranks must be unique and contiguous starting at 1")

        taxonomy_set = set(taxonomy_names)
        for rc in analysis.root_causes:
            if not rc.supporting_taxonomies:
                errors.append(f"root_cause rank {rc.rank} missing supporting_taxonomies")
            bad = [t for t in rc.supporting_taxonomies if t not in taxonomy_set]
            if bad:
                errors.append(f"root_cause rank {rc.rank} has unknown supporting_taxonomies: {bad}")
            if not rc.evidence:
                errors.append(f"root_cause rank {rc.rank} must include evidence")
            if not rc.tests:
                errors.append(f"root_cause rank {rc.rank} must include tests")

    valid_ranks = {rc.rank for rc in analysis.root_causes}
    for rec in analysis.recommendations:
        if rec.addresses_root_cause_rank not in valid_ranks:
            errors.append(
                f"recommendation addresses_root_cause_rank={rec.addresses_root_cause_rank} does not exist"
            )

    if not analysis.analysis_metadata.timestamp:
        errors.append("analysis_metadata.timestamp is required")

    if errors:
        raise ValueError("Hard validation failed:\n- " + "\n- ".join(errors))


@dataclass(frozen=True)
class SoftIssue:
    code: str
    message: str


def soft_validate(analysis: RootCauseAnalysis) -> list[SoftIssue]:
    issues: list[SoftIssue] = []

    summary_tokens = _tokenize(analysis.problem_summary)
    for rc in analysis.root_causes:
        cause_tokens = _tokenize(rc.cause)
        overlap = _jaccard(summary_tokens, cause_tokens)
        if overlap > 0.7:
            issues.append(
                SoftIssue(
                    code="symptom_echo",
                    message=f"Root cause #{rc.rank} may echo the symptom (Jaccard overlap {overlap:.2f}).",
                )
            )

        cause_lower = rc.cause.lower()
        if not any(m in cause_lower for m in MECHANISM_MARKERS):
            word_count = len(re.findall(r"\w+", rc.cause))
            if word_count < 10:
                issues.append(
                    SoftIssue(
                        code="no_mechanism_marker",
                        message=f"Root cause #{rc.rank} may lack causal mechanism wording.",
                    )
                )

        if any(v in cause_lower for v in VAGUE_TERMS) and len(cause_tokens) < 8:
            issues.append(
                SoftIssue(
                    code="vague_label",
                    message=f"Root cause #{rc.rank} may be too vague (label-like).",
                )
            )

    total_uncertainty = len(analysis.gaps_remaining) + len(analysis.assumptions)
    if total_uncertainty >= 8:
        for rc in analysis.root_causes:
            if rc.confidence >= 0.8:
                issues.append(
                    SoftIssue(
                        code="overconfident",
                        message=f"High confidence ({rc.confidence:.2f}) despite many gaps/assumptions.",
                    )
                )
                break

    return issues
