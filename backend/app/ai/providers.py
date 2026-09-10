"""LLM provider abstraction. API keys live only on the backend."""
from __future__ import annotations

import json
import logging
import time
from abc import ABC, abstractmethod

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)


class AIError(Exception):
    """Raised when a provider call fails."""


class LLMProvider(ABC):
    name: str = "base"

    @abstractmethod
    def chat(self, system: str, user: str, temperature: float = 0.2, max_tokens: int = 1500) -> str:
        ...

    def embed(self, text: str) -> list[float]:
        raise NotImplementedError(f"{self.name} does not support embeddings")


def parse_json_safe(text: str) -> dict:
    """Extract a JSON object from an LLM response, tolerating fences and prose."""
    if not text:
        raise AIError("Empty AI response")
    t = text.strip()
    if t.startswith("```"):
        t = t.strip("`")
        if t[:4].lower() == "json":
            t = t[4:]
    start = t.find("{")
    end = t.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise AIError("No JSON object found in AI response")
    try:
        # strict=False tolerates raw control characters (e.g. \r\n) inside
        # string values — a common quirk of pretty-printed LLM JSON output.
        return json.loads(t[start:end + 1], strict=False)
    except json.JSONDecodeError as e:
        raise AIError(f"Invalid JSON from AI: {e}") from e


def salvage_truncated_json(text: str) -> dict:
    """Best-effort parse of JSON cut off mid-generation (e.g. token budget hit).

    Walks the text tracking strings/escapes/bracket depth, closes whatever is
    open, and parses. A value cut mid-string simply comes back truncated —
    which is still far more useful than discarding the whole answer.
    """
    if not text:
        raise AIError("Empty AI response")
    t = text.strip()
    start = t.find("{")
    if start == -1:
        raise AIError("No JSON object found in AI response")
    t = t[start:]

    stack: list[str] = []
    in_string = False
    escape = False
    for ch in t:
        if escape:
            escape = False
        elif in_string:
            if ch == "\\":
                escape = True
            elif ch == '"':
                in_string = False
        elif ch == '"':
            in_string = True
        elif ch in "{[":
            stack.append(ch)
        elif ch in "}]":
            if stack:
                stack.pop()

    if in_string:
        t += '"'
    for open_ch in reversed(stack):
        t += "]" if open_ch == "[" else "}"

    try:
        return json.loads(t, strict=False)
    except json.JSONDecodeError as e:
        raise AIError(f"Unsalvageable truncated JSON: {e}") from e


class OpenAICompatibleProvider(LLMProvider):
    """Shared adapter for OpenAI-style chat APIs (OpenAI, Groq, OpenRouter)."""
    name = "openai-compatible"

    def __init__(self) -> None:
        raise NotImplementedError

    def configure(self, base_url: str, api_key: str, default_model: str) -> None:
        self.base = base_url.rstrip("/")
        self.headers = {"Authorization": f"Bearer {api_key}"}
        self.model = settings.chat_model or default_model

    def chat(self, system: str, user: str, temperature: float = 0.2, max_tokens: int = 1500) -> str:
        with httpx.Client(timeout=60) as client:
            r = client.post(
                f"{self.base}/chat/completions",
                headers=self.headers,
                json={
                    "model": self.model,
                    "messages": [
                        {"role": "system", "content": system},
                        {"role": "user", "content": user},
                    ],
                    "temperature": temperature,
                    "max_tokens": max_tokens,
                },
            )
            r.raise_for_status()
            return r.json()["choices"][0]["message"]["content"]

    def embed(self, text: str) -> list[float]:
        model = settings.embedding_model or "text-embedding-3-small"
        with httpx.Client(timeout=60) as client:
            r = client.post(
                f"{self.base}/embeddings",
                headers=self.headers,
                json={"model": model, "input": text},
            )
            r.raise_for_status()
            return r.json()["data"][0]["embedding"]


class OpenAIProvider(OpenAICompatibleProvider):
    name = "openai"

    def __init__(self) -> None:
        if not settings.openai_api_key:
            raise AIError("OPENAI_API_KEY not set")
        self.configure("https://api.openai.com/v1", settings.openai_api_key, "gpt-4o-mini")


class GroqProvider(OpenAICompatibleProvider):
    name = "groq"

    def __init__(self) -> None:
        if not settings.groq_api_key:
            raise AIError("GROQ_API_KEY not set")
        self.configure("https://api.groq.com/openai/v1", settings.groq_api_key, "llama-3.3-70b-versatile")


class OpenRouterProvider(OpenAICompatibleProvider):
    name = "openrouter"

    def __init__(self) -> None:
        if not settings.openrouter_api_key:
            raise AIError("OPENROUTER_API_KEY not set")
        self.configure("https://openrouter.ai/api/v1", settings.openrouter_api_key, "google/gemini-flash-1.5")


class AnthropicProvider(LLMProvider):
    name = "anthropic"

    def __init__(self) -> None:
        if not settings.anthropic_api_key:
            raise AIError("ANTHROPIC_API_KEY not set")
        self.base = "https://api.anthropic.com/v1"
        self.headers = {"x-api-key": settings.anthropic_api_key, "anthropic-version": "2023-06-01"}
        self.model = settings.chat_model or "claude-3-5-haiku-20241022"

    def chat(self, system: str, user: str, temperature: float = 0.2, max_tokens: int = 1500) -> str:
        with httpx.Client(timeout=60) as client:
            r = client.post(
                f"{self.base}/messages",
                headers=self.headers,
                json={
                    "model": self.model,
                    "system": system,
                    "max_tokens": max_tokens,
                    "messages": [{"role": "user", "content": user}],
                    "temperature": temperature,
                },
            )
            r.raise_for_status()
            return r.json()["content"][0]["text"]


class OllamaProvider(LLMProvider):
    name = "ollama"

    def __init__(self) -> None:
        self.base = settings.ollama_host.rstrip("/")
        self.model = settings.chat_model or "llama3.2:3b"
        self.embed_model = settings.embedding_model or "nomic-embed-text"

    def chat(self, system: str, user: str, temperature: float = 0.2, max_tokens: int = 1500) -> str:
        with httpx.Client(timeout=120) as client:
            r = client.post(
                f"{self.base}/api/chat",
                json={
                    "model": self.model,
                    "messages": [
                        {"role": "system", "content": system},
                        {"role": "user", "content": user},
                    ],
                    "stream": False,
                    "options": {"temperature": temperature},
                },
            )
            r.raise_for_status()
            return r.json()["message"]["content"]

    def embed(self, text: str) -> list[float]:
        with httpx.Client(timeout=120) as client:
            r = client.post(
                f"{self.base}/api/embeddings",
                json={"model": self.embed_model, "prompt": text},
            )
            r.raise_for_status()
            return r.json()["embedding"]


class GeminiProvider(LLMProvider):
    name = "gemini"

    def __init__(self) -> None:
        if not settings.gemini_api_key:
            raise AIError("GEMINI_API_KEY not set")
        self.key = settings.gemini_api_key
        # 'gemini-flash-latest' is a Google-maintained alias that always tracks
        # the current flash model — pinned snapshots (gemini-2.0-flash etc.)
        # get retired for new accounts and start returning 404.
        self.model = settings.chat_model or "gemini-flash-latest"

    def _payload(self, system: str, user: str, temperature: float, max_tokens: int) -> dict:
        return {
            "system_instruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": user}]}],
            "generationConfig": {
                "temperature": temperature,
                "maxOutputTokens": max_tokens,
                # Force well-formed JSON output — newer Gemini snapshots may
                # otherwise answer in prose even when the prompt asks for JSON.
                "responseMimeType": "application/json",
                # Thinking models (2.5+/3.x) spend hidden reasoning tokens from
                # the same maxOutputTokens budget, which can cut the visible
                # JSON off mid-generation. Disable thinking for this use case.
                **(
                    {"thinkingConfig": {"thinkingBudget": 0}}
                    if any(v in self.model for v in ("2.5", "3."))
                    else {}
                ),
            },
        }

    def _extract(self, data: dict) -> str:
        cand = (data.get("candidates") or [{}])[0]
        parts = cand.get("content", {}).get("parts") or []
        text = "".join(p.get("text", "") for p in parts)
        if not text:
            raise AIError(f"Gemini returned no text: {str(cand.get('finishReason', data.get('promptFeedback', '')))[:120]}")
        return text

    def chat(self, system: str, user: str, temperature: float = 0.2, max_tokens: int = 1500) -> str:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent?key={self.key}"
        with httpx.Client(timeout=60) as client:
            r = client.post(url, json=self._payload(system, user, temperature, max_tokens))
            r.raise_for_status()
            return self._extract(r.json())

    def chat_stream(self, system: str, user: str, temperature: float = 0.2, max_tokens: int = 1500):
        """Yield text deltas via Gemini's streamGenerateContent with alt=sse."""
        url = (f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}"
               f":streamGenerateContent?alt=sse&key={self.key}")
        with httpx.Client(timeout=120) as client:
            with client.stream("POST", url, json=self._payload(system, user, temperature, max_tokens)) as r:
                r.raise_for_status()
                for line in r.iter_lines():
                    if not line.startswith("data:"):
                        continue
                    payload = line[5:].strip()
                    if not payload or payload == "[DONE]":
                        continue
                    try:
                        chunk = json.loads(payload)
                    except json.JSONDecodeError:
                        continue
                    parts = (chunk.get("candidates") or [{}])[0].get("content", {}).get("parts") or []
                    for p in parts:
                        t = p.get("text", "")
                        if t:
                            yield t


_PROVIDERS = {
    "openai": OpenAIProvider,
    "anthropic": AnthropicProvider,
    "groq": GroqProvider,
    "openrouter": OpenRouterProvider,
    "ollama": OllamaProvider,
    "gemini": GeminiProvider,
}


def get_provider() -> LLMProvider:
    name = (settings.llm_provider or "").strip().lower()
    if not name:
        raise AIError("LLM_PROVIDER not configured")
    cls = _PROVIDERS.get(name)
    if cls is None:
        raise AIError(f"Unknown LLM_PROVIDER: {name}")
    return cls()


def stream_chat(system: str, user: str, purpose: str, user_id: int | None = None,
                max_tokens: int = 1500):
    """Yield raw text deltas from the configured provider.

    Raises AIError if no provider is configured. A stream that yields nothing
    (or dies mid-flight) raises AIError, so the caller can fall back to the
    non-streaming structured path.
    """
    try:
        provider = get_provider()
    except AIError:
        raise
    start = time.time()
    collected: list[str] = []
    if not hasattr(provider, "chat_stream"):
        raise AIError(f"{provider.name} does not support streaming")
    try:
        for delta in provider.chat_stream(system, user, temperature=0.2, max_tokens=max_tokens):
            collected.append(delta)
            yield delta
    except httpx.HTTPStatusError as e:
        status = e.response.status_code if e.response is not None else 0
        record_usage_safe(user_id, provider.name, getattr(provider, "model", "?"), purpose,
                          False, int((time.time() - start) * 1000), f"HTTP {status}")
        if status == 429:
            raise AIError("LLM rate limited (429)") from e
        raise AIError(f"LLM stream failed: HTTP {status}") from e
    except httpx.HTTPError as e:
        record_usage_safe(user_id, provider.name, getattr(provider, "model", "?"), purpose,
                          False, int((time.time() - start) * 1000), str(e)[:200])
        raise AIError(f"LLM stream connection failed: {e}") from e
    record_usage_safe(user_id, provider.name, getattr(provider, "model", "?"), purpose,
                      bool(collected), int((time.time() - start) * 1000))
    if not collected:
        raise AIError("Empty stream from provider")


def record_usage_safe(user_id, provider: str, model: str, purpose: str,
                      success: bool, latency_ms: int = 0, error_message: str | None = None) -> None:
    """Persist AI usage stats without ever crashing the request."""
    try:
        from app.core.database import SessionLocal
        from app.models import AIUsage

        db = SessionLocal()
        try:
            db.add(AIUsage(
                user_id=user_id,
                provider=provider[:50],
                model=str(model)[:120],
                purpose=purpose[:100],
                success=success,
                latency_ms=latency_ms,
                error_message=(error_message or "")[:500] or None,
            ))
            db.commit()
        finally:
            db.close()
    except Exception:  # noqa: BLE001
        logger.debug("AI usage logging skipped", exc_info=True)


def generate_structured(system: str, user: str, purpose: str, user_id: int | None = None,
                        max_tokens: int = 1500) -> dict:
    """Call the LLM and parse a JSON object. Retries once. Returns {} on failure.

    Callers MUST handle the empty-dict case with a safe fallback — the app
    never crashes because the LLM is unavailable or returns invalid JSON.
    """
    try:
        provider = get_provider()
    except AIError as e:
        logger.warning("AI unavailable for %s: %s", purpose, e)
        record_usage_safe(user_id, settings.llm_provider or "?", "-", purpose, False, 0, str(e))
        return {}

    last_error = ""
    for attempt in range(2):
        start = time.time()
        try:
            raw = provider.chat(system, user, temperature=0.2, max_tokens=max_tokens)
            data = parse_json_safe(raw)
            record_usage_safe(user_id, provider.name, getattr(provider, "model", "?"), purpose,
                              True, int((time.time() - start) * 1000))
            return data
        except Exception as e:  # noqa: BLE001
            last_error = str(e)
            logger.warning("AI call failed (%s) attempt %d: %s", purpose, attempt + 1, e)
            # Fail fast on rate limits — an immediate retry only adds load.
            if "429" in last_error or "rate limit" in last_error.lower():
                break

    record_usage_safe(user_id, settings.llm_provider or "?", "-", purpose, False, 0, last_error)
    return {}
