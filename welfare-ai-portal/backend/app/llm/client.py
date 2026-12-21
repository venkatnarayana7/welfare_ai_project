"""Provider-agnostic LLM adapter, with Groq's OpenAI-compatible API behind it (DRD s3 "LLM: provider-agnostic adapter").

Rate limits (found with the real service): the free tier allows 8,000 tokens per minute PER MODEL. A citizen must not wait a minute
for an answer (DRD s9 latency target), so:
  * a short wait (retry-after <= MAX_WAIT_SECONDS) is retried on the same model,
  * a longer one raises LLMRateLimited at once and the NEXT model is tried (each model has its own token bucket),
  * when every model is limited the caller falls back to showing the cited passages (an instant, safe answer).

Privacy and secrets (DRD s8): the API key is read from settings only and is never logged; prompts and answers are never
logged either (they contain the citizen's question) - only sizes and timings are.
"""

import logging
import time
from dataclasses import dataclass
from functools import lru_cache

import httpx

from app.config import get_settings

log = logging.getLogger("welfare.llm")
MAX_WAIT_SECONDS = 3.0


class LLMError(Exception):
    """The model could not be reached or did not answer (timeout, rate limit, server error, empty reply)."""


class LLMRateLimited(LLMError):
    """The provider's token / request limit is exhausted for this model for a while."""

    def __init__(self, retry_after: float) -> None:
        super().__init__(f"rate limited (retry in {retry_after:.0f}s)")
        self.retry_after = retry_after


@dataclass
class LLMResult:
    text: str
    model: str  # the model that actually answered (may be the fallback)
    seconds: float
    tokens: int | None


class GroqClient:
    def __init__(self, api_key: str, model: str, base_url: str, timeout: float, max_tokens: int, fallback_model: str | None = None,
                 transport: httpx.BaseTransport | None = None, sleep=time.sleep) -> None:
        self.model = model
        self.models = [model] + ([fallback_model] if fallback_model and fallback_model != model else [])
        self.max_tokens, self._sleep = max_tokens, sleep
        self._http = httpx.Client(base_url=base_url, timeout=timeout, transport=transport,
                                  headers={"Authorization": f"Bearer {api_key}"})

    def __repr__(self) -> str:  # never show headers (the key) in logs or tracebacks
        return f"GroqClient(models={self.models!r})"

    def complete(self, system: str, user: str, temperature: float = 0.1) -> LLMResult:
        last: LLMError | None = None
        for model in self.models:
            try:
                return self._complete_one(model, system, user, temperature)
            except LLMRateLimited as exc:
                log.warning("llm %s rate limited (%s); trying the next model" if model != self.models[-1] else "llm %s rate limited (%s)",
                            model, exc)
                last = exc
            except LLMError as exc:
                if "HTTP 401" in str(exc) or "HTTP 403" in str(exc):
                    raise  # a bad key will not get better on another model
                last = exc
        raise last or LLMError("no model configured")

    def _complete_one(self, model: str, system: str, user: str, temperature: float) -> LLMResult:
        body: dict = {"model": model, "temperature": temperature, "max_tokens": self.max_tokens,
                      "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
        if model.startswith("openai/gpt-oss"):
            body["reasoning_effort"] = "low"  # short grounded answers do not need long hidden reasoning (latency target, DRD s9)
        started = time.perf_counter()
        for attempt in range(2):
            try:
                resp = self._http.post("/chat/completions", json=body)
            except httpx.HTTPError as exc:
                if attempt == 1:
                    raise LLMError(f"request failed: {type(exc).__name__}") from None
                self._sleep(1.0)
                continue
            if resp.status_code == 429:
                try:
                    wait = float(resp.headers.get("retry-after", 5))
                except ValueError:
                    wait = 5.0
                if wait <= MAX_WAIT_SECONDS and attempt == 0:
                    self._sleep(wait)
                    continue
                raise LLMRateLimited(wait)
            if resp.status_code >= 500:
                if attempt == 1:
                    raise LLMError(f"provider returned HTTP {resp.status_code}")
                self._sleep(1.0)
                continue
            if resp.status_code != 200:
                raise LLMError(f"provider returned HTTP {resp.status_code}")
            try:
                data = resp.json()
                text = (data["choices"][0]["message"].get("content") or "").strip()
            except (ValueError, KeyError, IndexError, TypeError, AttributeError):
                raise LLMError("unexpected response shape") from None
            if not text:
                raise LLMError("empty answer")
            seconds = time.perf_counter() - started
            usage = data.get("usage")
            tokens = usage.get("total_tokens") if isinstance(usage, dict) else None
            log.info("llm call ok model=%s %.2fs tokens=%s prompt_chars=%d answer_chars=%d", model, seconds, tokens, len(system) + len(user), len(text))
            return LLMResult(text=text, model=model, seconds=seconds, tokens=tokens)
        raise LLMError("no attempt succeeded")  # pragma: no cover


@lru_cache
def get_llm() -> GroqClient | None:
    """The configured model, or None when no key is set (the chat then shows cited passages instead of a written answer)."""
    s = get_settings()
    if not s.groq_api_key:
        return None
    return GroqClient(s.groq_api_key, s.groq_model, s.groq_base_url, s.llm_timeout_seconds, s.llm_max_tokens, fallback_model=s.groq_fallback_model)
