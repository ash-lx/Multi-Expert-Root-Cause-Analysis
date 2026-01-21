from __future__ import annotations

import asyncio
import json
import re
import time
from collections import deque
from typing import Any, Optional, TypeVar

import instructor
import litellm
from litellm import acompletion
from litellm.caching import Cache
from litellm import exceptions as litellm_ex
from pydantic import BaseModel

from mercas.config import Settings

T = TypeVar("T", bound=BaseModel)


def _now_iso() -> str:
    # ISO-8601 without requiring extra deps
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _sanitize_json_like(text: str) -> str:
    # Remove common trailing commas which frequently appear in LLM outputs.
    return re.sub(r",\s*([}\]])", r"\1", text)


def _extract_json(text: str) -> Any:
    text = text.strip()
    if text.startswith("```"):
        # Strip fenced blocks if present
        parts = text.split("```")
        if len(parts) >= 3:
            text = parts[1].strip()
            if text.startswith("json"):
                text = text[4:].strip()

    # Try direct parse
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        try:
            return json.loads(_sanitize_json_like(text))
        except json.JSONDecodeError:
            pass

    # Try to locate the first JSON object/array
    first_obj = text.find("{")
    last_obj = text.rfind("}")
    if first_obj != -1 and last_obj != -1 and last_obj > first_obj:
        snippet = text[first_obj : last_obj + 1]
        try:
            return json.loads(snippet)
        except json.JSONDecodeError:
            return json.loads(_sanitize_json_like(snippet))

    first_arr = text.find("[")
    last_arr = text.rfind("]")
    if first_arr != -1 and last_arr != -1 and last_arr > first_arr:
        snippet = text[first_arr : last_arr + 1]
        try:
            return json.loads(snippet)
        except json.JSONDecodeError:
            return json.loads(_sanitize_json_like(snippet))

    raise ValueError("Could not extract valid JSON from model output.")


class LLMClient:
    def __init__(self, settings: Settings):
        self.settings = settings

        # Global LiteLLM cache (diskcache is an optional dependency)
        self._caching_enabled = True
        try:
            litellm.cache = Cache(type="disk", disk_cache_dir=settings.cache_dir)
        except ModuleNotFoundError:
            litellm.cache = None
            self._caching_enabled = False
        litellm.set_verbose = False

        self._semaphore = asyncio.Semaphore(max(1, settings.concurrency))
        self._rpm_limit = max(0, settings.rpm_limit)
        self._rpm_lock = asyncio.Lock()
        self._rpm_timestamps: deque[float] = deque()

        self.llm_calls = 0

    async def _wait_for_rpm_slot(self) -> None:
        if self._rpm_limit <= 0:
            return

        while True:
            async with self._rpm_lock:
                now = time.monotonic()
                # Drop timestamps older than 60s
                while self._rpm_timestamps and (now - self._rpm_timestamps[0]) >= 60.0:
                    self._rpm_timestamps.popleft()

                if len(self._rpm_timestamps) < self._rpm_limit:
                    self._rpm_timestamps.append(now)
                    return

                wait_s = 60.0 - (now - self._rpm_timestamps[0])

            await asyncio.sleep(max(0.05, wait_s))

    async def call_text(
        self,
        prompt: str,
        *,
        label: Optional[str] = None,
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        reasoning_effort: Optional[str] = None,
        system: Optional[str] = None,
        caching: bool = True,
    ) -> str:
        model = model or self.settings.model
        temperature = self.settings.temperature if temperature is None else temperature
        max_tokens = self.settings.max_tokens if max_tokens is None else max_tokens
        reasoning_effort = self.settings.reasoning_effort if reasoning_effort is None else reasoning_effort

        messages: list[dict[str, str]] = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        backoff_s = 0.75
        for attempt in range(1, 4):
            await self._wait_for_rpm_slot()
            async with self._semaphore:
                self.llm_calls += 1
                try:
                    call = acompletion(
                        model=model,
                        messages=messages,
                        temperature=temperature,
                        max_tokens=max_tokens,
                        caching=(caching and self._caching_enabled),
                        reasoning_effort=reasoning_effort,
                    )
                    if self.settings.timeout_s > 0:
                        resp = await asyncio.wait_for(call, timeout=self.settings.timeout_s)
                    else:
                        resp = await call
                    return resp.choices[0].message.content
                except litellm_ex.UnsupportedParamsError:
                    # Retry once without reasoning_effort if the provider rejects it.
                    if reasoning_effort:
                        reasoning_effort = None
                        continue
                    raise
                except (
                    asyncio.TimeoutError,
                    litellm_ex.APIConnectionError,
                    litellm_ex.RateLimitError,
                    litellm_ex.ServiceUnavailableError,
                    litellm_ex.InternalServerError,
                    litellm_ex.APIError,
                ):
                    if attempt >= 3:
                        raise
            # Backoff outside semaphore
            await asyncio.sleep(backoff_s)
            backoff_s *= 1.8

        raise RuntimeError("Unreachable: call_text retry loop fell through.")

    async def call_structured(
        self,
        prompt: str,
        response_model: type[T],
        *,
        label: Optional[str] = None,
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        reasoning_effort: Optional[str] = None,
        system: Optional[str] = None,
        caching: bool = True,
    ) -> T:
        model = model or self.settings.model
        temperature = self.settings.temperature if temperature is None else temperature
        max_tokens = self.settings.max_tokens if max_tokens is None else max_tokens
        reasoning_effort = self.settings.reasoning_effort if reasoning_effort is None else reasoning_effort

        messages: list[dict[str, str]] = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        # 1) Try instructor structured output with retries for transient API errors.
        client = instructor.from_litellm(acompletion)
        backoff_s = 0.75
        for attempt in range(1, 4):
            await self._wait_for_rpm_slot()
            async with self._semaphore:
                self.llm_calls += 1
                try:
                    call = client.chat.completions.create(
                        model=model,
                        messages=messages,
                        response_model=response_model,
                        temperature=temperature,
                        max_tokens=max_tokens,
                        caching=(caching and self._caching_enabled),
                        reasoning_effort=reasoning_effort,
                    )
                    if self.settings.timeout_s > 0:
                        return await asyncio.wait_for(call, timeout=self.settings.timeout_s)
                    return await call
                except litellm_ex.UnsupportedParamsError:
                    if reasoning_effort:
                        reasoning_effort = None
                        continue
                    raise
                except (
                    asyncio.TimeoutError,
                    litellm_ex.APIConnectionError,
                    litellm_ex.RateLimitError,
                    litellm_ex.ServiceUnavailableError,
                    litellm_ex.InternalServerError,
                    litellm_ex.APIError,
                ):
                    if attempt >= 3:
                        raise
                except Exception:
                    # Non-API errors here are usually schema/format issues; fall back below.
                    break

            await asyncio.sleep(backoff_s)
            backoff_s *= 1.8

        # 2) Fallback path: JSON-only output + repair loop.
        schema = json.dumps(response_model.model_json_schema(), indent=2)
        last_raw: str | None = None

        for repair_attempt in range(1, 4):
            if repair_attempt == 1:
                attempt_prompt = (
                    prompt
                    + "\n\nReturn ONLY strict JSON (double quotes, no trailing commas). No markdown, no commentary."
                )
            else:
                attempt_prompt = (
                    "You must output ONLY valid JSON that conforms exactly to the provided JSON Schema.\n\n"
                    f"JSON Schema:\n{schema}\n\n"
                    "Here is the INVALID output you must fix:\n"
                    f"{last_raw}\n\n"
                    "Return ONLY strict JSON (double quotes, no trailing commas). No markdown, no commentary."
                )

            last_raw = await self.call_text(
                attempt_prompt,
                label=label,
                model=model,
                temperature=temperature,
                max_tokens=max_tokens,
                reasoning_effort=reasoning_effort,
                system=system,
                caching=(caching and self._caching_enabled),
            )

            try:
                parsed = _extract_json(last_raw)
                return response_model.model_validate(parsed)
            except Exception:
                continue

        debug_name = f"last_llm_parse_error_{label or 'unknown'}.txt"
        try:
            with open(debug_name, "w", encoding="utf-8") as f:
                f.write(last_raw or "")
        except Exception:
            pass
        raise ValueError(
            f"Failed to parse/validate JSON for {label or 'call_structured'} after repair attempts. Wrote {debug_name}."
        )

    def build_metadata(self) -> dict[str, Any]:
        return {"mode": self.settings.mode, "llm_calls": self.llm_calls, "timestamp": _now_iso()}
