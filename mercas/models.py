from __future__ import annotations

from enum import Enum
from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class ProblemDomain(str, Enum):
    MANUFACTURING = "manufacturing"
    SAAS = "saas"
    SUPPLY_CHAIN = "supply_chain"
    FINANCE = "finance"
    OPERATIONS = "operations"
    OTHER = "other"


Likelihood = Literal["high", "medium", "low"]
Impact = Literal["high", "medium", "low"]
EvidenceStrength = Literal["strong", "moderate", "weak"]
Priority = Literal["high", "medium", "low"]
Effort = Literal["low", "medium", "high"]
EvidenceType = Literal["observed", "assumed", "inferred", "analogy"]


class Taxonomy(BaseModel):
    """A single analysis perspective/dimension."""

    name: str = Field(description="Short name, e.g., 'Technical', 'Operational'")
    description: str = Field(description="What this taxonomy examines (include boundaries)")
    focus_areas: list[str] = Field(description="Specific areas to investigate", min_length=1)
    frameworks: list[str] = Field(description="Frameworks to apply", min_length=0)


class Decomposition(BaseModel):
    """L10 output: Problem broken into taxonomies."""

    domain: ProblemDomain
    problem_summary: str
    taxonomies: list[Taxonomy] = Field(min_length=3, max_length=4)
    reasoning: str


class ProblemInput(BaseModel):
    """Raw input loaded from CLI or JSON."""

    model_config = ConfigDict(extra="allow")

    problem: str
    time_window: Optional[str] = None
    impact_metric: Optional[dict[str, Any]] = None
    context: Optional[dict[str, Any]] = None
    recent_changes: Optional[list[str]] = None
    available_data: Optional[list[str]] = None
    signals: Optional[dict[str, Any]] = None
    stakeholder_goal: Optional[str] = None
    notes: Optional[str] = None


class ClarificationQA(BaseModel):
    question: str
    answer: str


class ProblemContext(BaseModel):
    raw_problem: str
    structured_input: dict[str, Any] = Field(default_factory=dict)
    clarifications: list[ClarificationQA] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    normalized_context: str


class ClarifyingQuestions(BaseModel):
    questions: list[str] = Field(min_length=1)


class L1CoreAnalysis(BaseModel):
    key_findings: list[str] = Field(min_length=1)
    initial_hypotheses: list[str] = Field(min_length=2)
    evidence_gaps: list[str] = Field(default_factory=list)
    metrics_identified: list[str] = Field(default_factory=list)


class TestProposal(BaseModel):
    test: str
    expected_signal_if_true: str
    expected_signal_if_false: str
    effort: Effort


class PrioritizedHypothesis(BaseModel):
    hypothesis: str
    likelihood: Likelihood
    impact: Impact
    evidence_strength: EvidenceStrength
    tests: list[TestProposal] = Field(default_factory=list)


class L2DeepAnalysis(BaseModel):
    framework_analysis: str
    contextual_factors: list[str] = Field(default_factory=list)
    prioritized_hypotheses: list[PrioritizedHypothesis] = Field(min_length=1)
    risk_factors: list[str] = Field(default_factory=list)


class L3TrackSynthesis(BaseModel):
    best_explanation: str
    top_hypotheses: list[str] = Field(min_length=1)
    assumptions: list[str] = Field(default_factory=list)
    next_tests: list[TestProposal] = Field(min_length=1)
    confidence: float = Field(ge=0.0, le=1.0)


class TrackResult(BaseModel):
    taxonomy_name: str
    taxonomy: Taxonomy
    l1: L1CoreAnalysis
    l2: L2DeepAnalysis
    l3: L3TrackSynthesis


class EvidenceItem(BaseModel):
    claim: str
    type: EvidenceType
    support: str


class RootCause(BaseModel):
    rank: int
    cause: str
    confidence: float = Field(ge=0.0, le=1.0)
    supporting_taxonomies: list[str] = Field(min_length=1)
    evidence: list[EvidenceItem] = Field(min_length=1)
    tests: list[TestProposal] = Field(min_length=1)


class Recommendation(BaseModel):
    priority: Priority
    action: str
    addresses_root_cause_rank: int
    implementation_notes: str
    risks: list[str] = Field(default_factory=list)


class ContestedFinding(BaseModel):
    topic: str
    why_contested: str
    what_would_resolve: list[str] = Field(default_factory=list)


class AnalysisMetadata(BaseModel):
    mode: str = "mvp"
    llm_calls: int = 0
    timestamp: str


class RootCauseAnalysis(BaseModel):
    problem_summary: str
    taxonomies: list[Taxonomy] = Field(min_length=3, max_length=4)
    root_causes: list[RootCause] = Field(min_length=1)
    recommendations: list[Recommendation] = Field(default_factory=list)
    contested_findings: list[ContestedFinding] = Field(default_factory=list)
    gaps_remaining: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    analysis_metadata: AnalysisMetadata

