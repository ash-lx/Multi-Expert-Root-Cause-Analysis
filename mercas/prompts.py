from __future__ import annotations

import os
from functools import lru_cache


PROMPTS_DIR = os.path.join(os.path.dirname(__file__), "prompts")


@lru_cache(maxsize=64)
def load_prompt(name: str) -> str:
    path = os.path.join(PROMPTS_DIR, f"{name}.txt")
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def format_prompt(template: str, **kwargs: object) -> str:
    try:
        return template.format_map(kwargs)
    except KeyError as e:
        missing = e.args[0]
        raise KeyError(f"Missing prompt variable: {missing}") from e

