from __future__ import annotations

import os
from dataclasses import dataclass


def _get_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def _get_float(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return float(raw)
    except ValueError:
        return default


def _get_str(name: str, default: str) -> str:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    return raw


@dataclass(frozen=True)
class Settings:
    mode: str = "mvp"
    model: str = _get_str("MERCAS_MODEL", "gemini/gemini-3-flash-preview")
    reasoning_effort: str = _get_str("MERCAS_REASONING_EFFORT", "low")
    temperature: float = _get_float("MERCAS_TEMPERATURE", 1.0)
    max_tokens: int = _get_int("MERCAS_MAX_TOKENS", 2000)
    cache_dir: str = _get_str("MERCAS_CACHE_DIR", ".cache/llm")
    concurrency: int = _get_int("MERCAS_CONCURRENCY", 4)
    rpm_limit: int = _get_int("MERCAS_RPM_LIMIT", 10)
    max_clarifying_questions: int = _get_int("MERCAS_MAX_CLARIFYING_QUESTIONS", 5)

