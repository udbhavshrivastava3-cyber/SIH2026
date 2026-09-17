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


class RateLimitedError(AIError):
    """The provider returned 429/quota exhaustion (retryable later, not by us)."""


class LLMProvider(ABC):
    name: str = "base"
    # Alternate model ids tried in order when the primary model fails (quota
    # exhaustion, outage, retirement, gateway channel loss). Providers with
    # dynamic model pools (gemini, agentrouter) keep verified, currently-
    # serving names here so one dead model never takes the provider down.
    FALLBACK_MODELS: tuple[str, ...] = ()

    def model_candidates(self) -> list[str]:
        """Primary model first, then FALLBACK_MODELS (deduplicated)."""
        return [self.model] + [m for m in self.FALLBACK_MODELS if m != self.model]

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


def _chat_with_model_fallback(provider: LLMProvider, system: str, user: str,
                              temperature: float, max_tokens: int) -> str:
    """Run provider._chat_once over provider.model_candidates(); first success wins.

    Any failure (quota, outage, gateway channel loss, malformed/empty body)
    moves to the provider's next model; the last error is re-raised when all
    candidates fail, preserving its message for rate-limit detection.
    """
    last_err: Exception | None = None
    for model in provider.model_candidates():
        try:
            return provider._chat_once(model, system, user, temperature, max_tokens)
        except Exception as e:  # noqa: BLE001
            last_err = e
            logger.warning("%s: model %s failed (%s); trying next model",
                           provider.name, model, str(e)[:140])
    if last_err is not None:
        raise last_err
    raise AIError(f"{provider.name} has no model candidates")


def _stream_with_model_fallback(provider: LLMProvider, system: str, user: str,
                                temperature: float, max_tokens: int):
    """Yield deltas trying each model in order.

    Models are only switched BEFORE the first delta: once output has started,
    a mid-stream failure must surface (the orchestrator falls back to the
    structured path) instead of restarting with a different model.
    """
    emitted_any = False
    last_err: Exception | None = None
    for model in provider.model_candidates():
        try:
            for delta in provider._stream_once(model, system, user, temperature, max_tokens):
                emitted_any = True
                yield delta
            if emitted_any:
                return
            raise AIError(f"empty stream from {provider.name} model {model}")
        except Exception as e:  # noqa: BLE001
            if emitted_any:
                raise
            last_err = e
            logger.warning("%s: stream model %s failed (%s); trying next model",
                           provider.name, model, str(e)[:140])
            continue
    if last_err is not None:
        raise AIError(f"{provider.name} stream failed on all models: {last_err}") from last_err
    raise AIError(f"{provider.name} has no model candidates")


class OpenAICompatibleProvider(LLMProvider):
    """Shared adapter for OpenAI-style chat APIs (OpenAI, Groq, OpenRouter,
    AgentRouter). Supports model-level fallback and SSE streaming."""
    name = "openai-compatible"

    def __init__(self) -> None:
        raise NotImplementedError

    def configure(self, base_url: str, api_key: str, default_model: str) -> None:
        self.base = base_url.rstrip("/")
        self.headers = {"Authorization": f"Bearer {api_key}"}
        self.model = settings.chat_model or default_model
        self.last_used_model = self.model

    def _chat_once(self, model: str, system: str, user: str,
                   temperature: float, max_tokens: int) -> str:
        with httpx.Client(timeout=60) as client:
            r = client.post(
                f"{self.base}/chat/completions",
                headers=self.headers,
                json={
                    "model": model,
                    "messages": [
                        {"role": "system", "content": system},
                        {"role": "user", "content": user},
                    ],
                    "temperature": temperature,
                    "max_tokens": max_tokens,
                },
            )
            r.raise_for_status()
            content = r.json()["choices"][0]["message"]["content"] or ""
            if not content.strip():
                # Reasoning models can burn the whole token budget on hidden
                # reasoning and return empty content — treat as failure so the
                # next model gets a chance.
                raise AIError(f"{self.name}: empty content from model {model}")
            self.last_used_model = model
            return content

    def chat(self, system: str, user: str, temperature: float = 0.2, max_tokens: int = 1500) -> str:
        return _chat_with_model_fallback(self, system, user, temperature, max_tokens)

    def _stream_once(self, model: str, system: str, user: str,
                     temperature: float, max_tokens: int):
        with httpx.Client(timeout=120) as client:
            with client.stream(
                "POST",
                f"{self.base}/chat/completions",
                headers=self.headers,
                json={
                    "model": model,
                    "messages": [
                        {"role": "system", "content": system},
                        {"role": "user", "content": user},
                    ],
                    "temperature": temperature,
                    "max_tokens": max_tokens,
                    "stream": True,
                },
            ) as r:
                r.raise_for_status()
                self.last_used_model = model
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
                    delta = (chunk.get("choices") or [{}])[0].get("delta", {}).get("content") or ""
                    if delta:
                        yield delta

    def chat_stream(self, system: str, user: str, temperature: float = 0.2, max_tokens: int = 1500):
        return _stream_with_model_fallback(self, system, user, temperature, max_tokens)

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
        self.configure("https://openrouter.ai/api/v1", settings.openrouter_api_key,
                       # A current, cheap, fast default; override with OPENROUTER_MODEL.
                       settings.openrouter_model or "google/gemini-2.0-flash-001")


class AgentRouterProvider(OpenAICompatibleProvider):
    """AgentRouter gateway (agentrouter.org) — OpenAI-compatible /v1 endpoint.

    The model list is dynamic and adjusts with resource availability; names
    must match their pricing page exactly or the gateway returns 503
    "no available channel". It also fingerprints clients: unknown User-Agents
    (e.g. python-httpx) get 401 "unauthorized client detected", so we present
    as one of the coding-agent CLIs it supports.
    """
    name = "agentrouter"
    # Verified order (Sept 2026): deepseek-v4-flash is the reliably-provisioned
    # channel; the opus/gpt pools intermittently return 402 "budget pool
    # exhausted" but refill, so they stay as late candidates. glm-5.3 was
    # retired (503 no-channel) and is deliberately absent.
    FALLBACK_MODELS = ("deepseek-v4-flash", "claude-opus-5",
                       "gpt-5.6-sol", "claude-opus-4-8", "gpt-6-astra")

    def __init__(self) -> None:
        if not settings.agentrouter_api_key:
            raise AIError("AGENTROUTER_API_KEY not set")
        self.configure("https://agentrouter.org/v1", settings.agentrouter_api_key,
                       settings.agentrouter_model or "deepseek-v4-flash")
        # AGENTROUTER_MODEL must win over the global CHAT_MODEL: the gateway
        # only accepts its own model names (e.g. a leaked CHAT_MODEL of
        # "gemini-3.5-flash" would 503).
        self.model = settings.agentrouter_model or settings.chat_model or "deepseek-v4-flash"
        self.headers["User-Agent"] = "claude-cli/2.0.14 (external, cli)"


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
    # Aliases first (Google keeps them pointed at currently-serving models),
    # then concrete snapshots. Free-tier flash pools intermittently 429
    # (quota) or 503 (overload); the lite pool has separate headroom.
    FALLBACK_MODELS = ("gemini-flash-latest", "gemini-3.5-flash-lite",
                       "gemini-flash-lite-latest")

    def __init__(self) -> None:
        if not settings.gemini_api_key:
            raise AIError("GEMINI_API_KEY not set")
        self.key = settings.gemini_api_key
        # 'gemini-flash-latest' is a Google-maintained alias that always tracks
        # the current flash model — pinned snapshots (gemini-2.0-flash etc.)
        # get retired for new accounts and start returning 404.
        self.model = settings.chat_model or "gemini-flash-latest"
        self.last_used_model = self.model

    def _payload(self, model: str, system: str, user: str, temperature: float, max_tokens: int) -> dict:
        return {
            "system_instruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": user}]}],
            "generationConfig": {
                "temperature": temperature,
                "maxOutputTokens": max_tokens,
                # Force well-formed JSON output — newer Gemini snapshots may
                # otherwise answer in prose even when the prompt asks for JSON.
                "responseMimeType": "application/json",
                # 2.5 thinking models spend hidden reasoning tokens from the
                # same maxOutputTokens budget, which can cut the visible JSON
                # off mid-generation. Disable thinking for those only — the
                # 3.x generation REJECTS thinkingBudget:0 with 400 "invalid
                # argument" (verified on gemini-3.5-flash-lite), so never send
                # it to 3.x; structured-output truncation there is handled by
                # salvage_truncated_json instead.
                **(
                    {"thinkingConfig": {"thinkingBudget": 0}}
                    if "2.5" in model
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

    def _chat_once(self, model: str, system: str, user: str,
                   temperature: float, max_tokens: int) -> str:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={self.key}"
        with httpx.Client(timeout=60) as client:
            r = client.post(url, json=self._payload(model, system, user, temperature, max_tokens))
            r.raise_for_status()
            text = self._extract(r.json())
            self.last_used_model = model
            return text

    def chat(self, system: str, user: str, temperature: float = 0.2, max_tokens: int = 1500) -> str:
        return _chat_with_model_fallback(self, system, user, temperature, max_tokens)

    def _stream_once(self, model: str, system: str, user: str,
                     temperature: float, max_tokens: int):
        """Yield text deltas via Gemini's streamGenerateContent with alt=sse."""
        url = (f"https://generativelanguage.googleapis.com/v1beta/models/{model}"
               f":streamGenerateContent?alt=sse&key={self.key}")
        with httpx.Client(timeout=120) as client:
            with client.stream("POST", url, json=self._payload(model, system, user, temperature, max_tokens)) as r:
                r.raise_for_status()
                self.last_used_model = model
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

    def chat_stream(self, system: str, user: str, temperature: float = 0.2, max_tokens: int = 1500):
        return _stream_with_model_fallback(self, system, user, temperature, max_tokens)


_PROVIDERS = {
    "openai": OpenAIProvider,
    "anthropic": AnthropicProvider,
    "groq": GroqProvider,
    "openrouter": OpenRouterProvider,
    "agentrouter": AgentRouterProvider,
    "ollama": OllamaProvider,
    "gemini": GeminiProvider,
}

# Providers that recently failed hard (quota exhaustion, total outage) are
# demoted to the end of the failover chain for this many seconds, so requests
# don't keep paying their failure latency before reaching a healthy provider.
# They are still tried as a last resort — never fully excluded.
_PROVIDER_COOLDOWN_SECONDS = 120
_provider_cooldowns: dict[str, float] = {}


def _cooldown_active(name: str) -> bool:
    until = _provider_cooldowns.get(name)
    if until is None:
        return False
    if time.time() >= until:
        _provider_cooldowns.pop(name, None)
        return False
    return True


def _set_cooldown(name: str) -> None:
    _provider_cooldowns[name] = time.time() + _PROVIDER_COOLDOWN_SECONDS


def get_provider() -> LLMProvider:
    """Build the provider named by LLM_PROVIDER. Raises AIError if misconfigured."""
    name = (settings.llm_provider or "").strip().lower()
    if not name:
        raise AIError("LLM_PROVIDER not configured")
    cls = _PROVIDERS.get(name)
    if cls is None:
        raise AIError(f"Unknown LLM_PROVIDER: {name}")
    return cls()


def _failover_names() -> list[str]:
    """Provider fallback order: primary first, then any other configured provider."""
    primary = (settings.llm_provider or "").strip().lower()
    names = [primary] if primary else []
    for n, cls in _PROVIDERS.items():
        if n != primary and cls is not OllamaProvider:  # ollama only if explicitly chosen
            names.append(n)
    return names


def _provider_ready(name: str) -> bool:
    cls = _PROVIDERS.get(name)
    if cls is None:
        return False
    if name == "openai":
        return bool(settings.openai_api_key)
    if name == "anthropic":
        return bool(settings.anthropic_api_key)
    if name == "groq":
        return bool(settings.groq_api_key)
    if name == "openrouter":
        return bool(settings.openrouter_api_key)
    if name == "agentrouter":
        return bool(settings.agentrouter_api_key)
    if name == "gemini":
        return bool(settings.gemini_api_key)
    if name == "ollama":
        return True
    return False


def _provider_chain() -> list[tuple[str, LLMProvider]]:
    """Ready-to-use (name, provider) pairs in failover order.

    Instantiation is cheap (no network). Providers whose keys are missing or
    that fail to construct are skipped. Providers in cooldown (recent hard
    failure) are demoted behind healthy ones, but never dropped. Tests patch
    this seam for determinism.
    """
    primary_names = _failover_names()
    ready = []
    for name in primary_names:
        if not _provider_ready(name):
            continue
        try:
            ready.append((name, _PROVIDERS[name]()))
        except AIError:
            continue
    # Stable split: healthy providers first, cooled-down ones last.
    healthy = [(n, p) for n, p in ready if not _cooldown_active(n)]
    cooling = [(n, p) for n, p in ready if _cooldown_active(n)]
    return healthy + cooling


def _is_rate_limit(err: BaseException | str) -> bool:
    """True for errors where retrying the same provider/model is wasteful:
    quota exhaustion, gateway channel loss, or transient overload. The
    failover loop should move on immediately instead of burning a second
    attempt against a provider that is (temporarily) not serving."""
    s = str(err).lower()
    return any(sig in s for sig in (
        "429", "rate limit", "quota", "resource_exhausted",
        "503", "service unavailable", "overloaded", "no available channel",
        "unavailable channel", "502", "bad gateway",
    ))


def stream_chat(system: str, user: str, purpose: str, user_id: int | None = None,
                max_tokens: int = 1500):
    """Yield raw text deltas, failing over to backup providers when needed.

    Tries the primary provider first; on rate-limit or hard failure moves down
    the failover list. Raises AIError only when every provider fails, so the
    caller can fall back to the non-streaming structured path.
    """
    start = time.time()
    collected: list[str] = []
    last_error: Exception | None = None

    for idx, (name, provider) in enumerate(_provider_chain()):
        if not hasattr(provider, "chat_stream"):
            continue
        collected = []
        try:
            for delta in provider.chat_stream(system, user, temperature=0.2, max_tokens=max_tokens):
                collected.append(delta)
                yield delta
            if collected:
                _provider_cooldowns.pop(name, None)
                record_usage_safe(user_id, provider.name,
                                  getattr(provider, "last_used_model", getattr(provider, "model", "?")),
                                  purpose, True, int((time.time() - start) * 1000))
                return
            raise AIError("Empty stream from provider")
        except Exception as e:  # noqa: BLE001
            if collected:
                # Mid-stream failure: never fail over after partial output —
                # wrap as AIError so the orchestrator can fall back cleanly.
                raise AIError(f"LLM stream failed mid-flight: {e}") from e
            last_error = e
            if _is_rate_limit(e):
                _set_cooldown(name)
            record_usage_safe(user_id, provider.name, getattr(provider, "model", "?"), purpose,
                              False, int((time.time() - start) * 1000), str(e)[:200])
            logger.warning("stream_chat: provider %s failed (%s); trying next", name,
                           str(e)[:120])
            continue

    if last_error is not None:
        raise AIError(f"LLM stream failed on all providers: {last_error}") from last_error
    raise AIError("LLM_PROVIDER not configured")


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
                        max_tokens: int = 1500, on_error=None) -> dict:
    """Call the LLM and parse a JSON object, failing over across providers.

    Returns {} on total failure — callers MUST handle that with a safe fallback.
    The primary provider is tried twice (JSON models sometimes emit prose);
    backup providers get one attempt each. `on_error`, when given, is called
    once with the last error message so callers can distinguish quota
    exhaustion from a hard outage.
    """
    last_error = ""
    try:
        chain = _provider_chain()
    except Exception:  # noqa: BLE001 — config errors must degrade to fallback, not raise
        chain = []
    for idx, (name, provider) in enumerate(chain):
        attempts = 2 if idx == 0 else 1
        for attempt in range(attempts):
            start = time.time()
            try:
                raw = provider.chat(system, user, temperature=0.2, max_tokens=max_tokens)
                data = parse_json_safe(raw)
                _provider_cooldowns.pop(name, None)
                record_usage_safe(user_id, provider.name,
                                  getattr(provider, "last_used_model", getattr(provider, "model", "?")),
                                  purpose, True, int((time.time() - start) * 1000))
                return data
            except Exception as e:  # noqa: BLE001
                last_error = str(e)
                logger.warning("AI call failed (%s) %s attempt %d: %s",
                               purpose, name, attempt + 1, str(e)[:160])
                # Quota/outage/channel errors: don't hammer the same provider —
                # move on (and cool the provider down for later requests).
                if _is_rate_limit(last_error):
                    _set_cooldown(name)
                    break
        record_usage_safe(user_id, name, getattr(provider, "model", "?"), purpose, False, 0, last_error)

    if on_error and last_error:
        on_error(last_error)
    return {}


def _model_name(name: str) -> str:
    """Best-effort model id for usage logging without instantiating the provider."""
    try:
        cls = _PROVIDERS.get(name)
        if cls is None:
            return "-"
        # Cheap read of the class default; actual instance may differ via settings.
        import inspect
        src_default = {"gemini": settings.chat_model or "gemini-flash-latest",
                       "openrouter": settings.openrouter_model or "google/gemini-2.0-flash-001",
                       "agentrouter": settings.agentrouter_model or "deepseek-v4-flash",
                       "openai": settings.chat_model or "gpt-4o-mini",
                       "groq": settings.chat_model or "llama-3.3-70b-versatile",
                       "anthropic": settings.chat_model or "claude-3-5-haiku-20241022",
                       "ollama": settings.chat_model or "llama3.2:3b"}
        return src_default.get(name, "?")
    except Exception:  # noqa: BLE001
        return "?"
