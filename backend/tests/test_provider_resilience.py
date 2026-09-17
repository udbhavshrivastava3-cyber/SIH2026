"""Provider resilience: model-level fallback, SSE parsing, payload correctness.

All tests are fully mocked — no live network calls. Live verification was done
separately during development; CI stays offline.
"""
import json
import time
from types import SimpleNamespace

import httpx
import pytest

import app.ai.providers as prov
from app.ai.providers import (
    AIError,
    _chat_with_model_fallback,
    _is_rate_limit,
    _stream_with_model_fallback,
)


class FakeProvider(prov.LLMProvider):
    """Records per-model calls; script outcomes keyed by model name."""
    name = "fake"

    def __init__(self, primary="m1", fallback=(), outcomes=None, stream_outcomes=None):
        self.model = primary
        self.FALLBACK_MODELS = tuple(fallback)  # instance attr shadows class default
        self.calls: list[str] = []
        self.stream_calls: list[str] = []
        self.outcomes = outcomes or {}
        self.stream_outcomes = stream_outcomes or {}
        self.last_used_model = None

    def _chat_once(self, model, system, user, temperature, max_tokens):
        self.calls.append(model)
        out = self.outcomes[model]
        if isinstance(out, Exception):
            raise out
        self.last_used_model = model
        return out

    def _stream_once(self, model, system, user, temperature, max_tokens):
        self.stream_calls.append(model)
        out = self.stream_outcomes[model]
        if isinstance(out, Exception):
            raise out
        for d in out:
            if isinstance(d, Exception):  # mid-stream death after prior deltas
                raise d
            self.last_used_model = model
            yield d

    def chat(self, system, user, temperature=0.2, max_tokens=1500):
        return prov._chat_with_model_fallback(self, system, user, temperature, max_tokens)


class TestModelFallbackChat:
    def test_first_model_success(self):
        p = FakeProvider(outcomes={"m1": '{"a": 1}'})
        assert _chat_with_model_fallback(p, "s", "u", 0.2, 100) == '{"a": 1}'
        assert p.calls == ["m1"]
        assert p.last_used_model == "m1"

    def test_falls_to_second_model(self):
        p = FakeProvider(fallback=("m2",), outcomes={"m1": AIError("429 quota"), "m2": "ok"})
        assert _chat_with_model_fallback(p, "s", "u", 0.2, 100) == "ok"
        assert p.calls == ["m1", "m2"]
        assert p.last_used_model == "m2"

    def test_all_models_fail_reraises_last(self):
        p = FakeProvider(fallback=("m2",), outcomes={"m1": AIError("boom"), "m2": AIError("final")})
        with pytest.raises(AIError, match="final"):
            _chat_with_model_fallback(p, "s", "u", 0.2, 100)
        assert p.calls == ["m1", "m2"]

    def test_candidates_deduped(self):
        p = FakeProvider(primary="m1", fallback=("m2", "m1"))
        assert p.model_candidates() == ["m1", "m2"]


class TestModelFallbackStream:
    def test_switches_model_before_first_delta(self):
        p = FakeProvider(fallback=("m2",), stream_outcomes={"m1": AIError("503 unavailable"),
                                                            "m2": ["hello ", "world"]})
        assert list(_stream_with_model_fallback(p, "s", "u", 0.2, 100)) == ["hello ", "world"]
        assert p.stream_calls == ["m1", "m2"]

    def test_no_fails_over_midstream(self):
        p = FakeProvider(stream_outcomes={"m1": ["partial ", AIError("connection died")]})
        gen = _stream_with_model_fallback(p, "s", "u", 0.2, 100)
        assert next(gen) == "partial "
        with pytest.raises(AIError):  # mid-stream failure surfaces
            list(gen)
        assert p.stream_calls == ["m1"]  # never tried m2 after output started

    def test_empty_stream_tries_next_model(self):
        p = FakeProvider(fallback=("m2",), stream_outcomes={"m1": [], "m2": ["x"]})
        assert list(_stream_with_model_fallback(p, "s", "u", 0.2, 100)) == ["x"]


def _sse(chunks):
    lines = []
    for c in chunks:
        lines.append(f"data: {json.dumps(c)}")
    return "\n\n".join(lines) + "\n\ndata: [DONE]\n\n"


class TestOpenAICompatibleSSE:
    @staticmethod
    def _mock_client(monkeypatch, handler):
        real_client = httpx.Client

        class _Client(real_client):
            def __init__(self, *a, **k):
                super().__init__(transport=httpx.MockTransport(handler), *a, **k)

        monkeypatch.setattr(prov.httpx, "Client", _Client)

    def _ns(self, **extra):
        ns = SimpleNamespace(
            name="fake", base="https://x/v1", headers={}, model="m1",
            FALLBACK_MODELS=(), model_candidates=lambda: ["m1"],
            last_used_model=None,
        )
        # Bind the unbound implementations so ns._stream_once(model, ...) works
        ns._stream_once = prov.OpenAICompatibleProvider._stream_once.__get__(ns)
        ns._chat_once = prov.OpenAICompatibleProvider._chat_once.__get__(ns)
        for k, v in extra.items():
            setattr(ns, k, v)
        return ns

    def test_stream_parses_sse_deltas(self, monkeypatch):
        def handler(request):
            return httpx.Response(200, content=_sse([{"choices": [{"delta": {"content": "he"}}]},
                                                     {"choices": [{"delta": {"content": "llo"}}]}]).encode(),
                                  headers={"content-type": "text/event-stream"})
        self._mock_client(monkeypatch, handler)
        p = self._ns()
        assert list(prov._stream_with_model_fallback(p, "s", "u", 0.2, 10)) == ["he", "llo"]

    def test_stream_request_shape(self, monkeypatch):
        captured = {}

        def handler(request):
            captured["url"] = str(request.url)
            captured["body"] = json.loads(request.content)
            captured["headers"] = dict(request.headers)
            return httpx.Response(200, content=_sse([{"choices": [{"delta": {"content": "x"}}]}]).encode(),
                                  headers={"content-type": "text/event-stream"})
        self._mock_client(monkeypatch, handler)
        p = self._ns(headers={"Authorization": "Bearer k"})
        list(prov._stream_with_model_fallback(p, "sys", "usr", 0.2, 10))
        assert captured["url"] == "https://x/v1/chat/completions"
        assert captured["body"]["model"] == "m1"
        assert captured["body"]["stream"] is True
        assert captured["body"]["max_tokens"] == 10
        assert captured["body"]["messages"][0] == {"role": "system", "content": "sys"}
        assert captured["headers"]["authorization"] == "Bearer k"  # httpx lowercases header keys

    def test_chat_rejects_empty_content(self, monkeypatch):
        def handler(request):
            return httpx.Response(200, json={"choices": [{"message": {"content": "  "}}]})
        self._mock_client(monkeypatch, handler)
        p = self._ns()
        with pytest.raises(AIError, match="empty content"):
            prov._chat_with_model_fallback(p, "s", "u", 0.2, 10)

    def test_chat_returns_content(self, monkeypatch):
        def handler(request):
            return httpx.Response(200, json={"choices": [{"message": {"content": "pong"}}]})
        self._mock_client(monkeypatch, handler)
        p = self._ns()
        assert prov._chat_with_model_fallback(p, "s", "u", 0.2, 10) == "pong"
        assert p.last_used_model == "m1"


class TestRateLimitClassification:
    def test_429_and_quota(self):
        assert _is_rate_limit("Client error '429 Too Many Requests'")
        assert _is_rate_limit("You exceeded your quota")

    def test_503_and_channel_and_overload(self):
        assert _is_rate_limit("503 no available channel for model")
        assert _is_rate_limit("Server error '503 Service Unavailable'")
        assert _is_rate_limit("model is overloaded")

    def test_hard_errors_not_classified(self):
        assert not _is_rate_limit("Invalid JSON from AI")
        assert not _is_rate_limit("400 invalid argument")


class TestProviderCooldown:
    @pytest.fixture(autouse=True)
    def _clean(self):
        prov._provider_cooldowns.clear()
        yield
        prov._provider_cooldowns.clear()

    def test_rate_limit_error_sets_cooldown(self, monkeypatch):
        dead = FakeProvider(outcomes={"m1": AIError("429 quota")})
        healthy = FakeProvider(outcomes={"m1": '{"ok": true}'})
        monkeypatch.setattr(prov, "_provider_chain",
                            lambda: [("dead", dead), ("healthy", healthy)])
        result = prov.generate_structured("s", "u", purpose="t")
        assert result == {"ok": True}  # failover reached the healthy provider
        assert prov._cooldown_active("dead") is True   # 429 demoted it
        assert prov._cooldown_active("healthy") is False

    def test_cooled_provider_demoted_not_dropped(self, monkeypatch):
        prov._set_cooldown("b")
        a = FakeProvider(primary="a1", outcomes={"a1": "ok"})
        b = FakeProvider(primary="b1", outcomes={"b1": "ok"})
        monkeypatch.setattr(prov, "_failover_names", lambda: ["a", "b"])
        monkeypatch.setattr(prov, "_provider_ready", lambda n: True)
        monkeypatch.setattr(prov, "_PROVIDERS", {"a": lambda: a, "b": lambda: b})
        chain = prov._provider_chain()
        assert [n for n, _ in chain] == ["a", "b"]  # healthy first, cooled last

    def test_cooldown_expires(self):
        prov._provider_cooldowns["x"] = time.time() - 1
        assert prov._cooldown_active("x") is False

    def test_success_clears_cooldown(self, monkeypatch):
        prov._set_cooldown("a")
        a = FakeProvider(primary="a1", outcomes={"a1": '{"v": 1}'})
        monkeypatch.setattr(prov, "_provider_chain", lambda: [("a", a)])
        assert prov.generate_structured("s", "u", purpose="t") == {"v": 1}
        assert prov._cooldown_active("a") is False
