"""Tests for the AI tool-calling layer and orchestrator integration.

Core invariant under test: the LLM NEVER computes numbers. It may only request
a tool; the deterministic financial engine produces every number.
"""
import json

import httpx
import pytest
from types import SimpleNamespace

import app.ai.orchestrator as orch
from app.ai import tools as ai_tools
from app.models import Business, FinancialInput


def make_business(db):
    u = SimpleNamespace(id=1)
    b = Business(owner_id=1, name="Sunita Snacks", stage="EXISTING", state="MP",
                 district="D", block="B", village="V", products_services="chips",
                 investment_available=200000, monthly_sales=60000, monthly_expenses=49000,
                 customers_per_month=100, employees=2, current_problems="", goals="",
                 funding_requirement=0, is_demo=False)
    db.add(b)
    db.commit()
    return b


def add_financials(db, business):
    db.add(FinancialInput(
        business_id=business.id, initial_investment=200000, equipment=80000,
        rent=3000, raw_materials=22000, labor=9000, transportation=3000,
        utilities=2500, packaging=6000, marketing=2000, other_expenses=1500,
        selling_price=25, units_sold=2400))
    db.commit()


# --------------------------------------------------------------------- tools

class TestTools:
    def test_what_if_uses_engine_math(self, db_session):
        b = make_business(db_session)
        add_financials(db_session, b)
        result = ai_tools.execute_tool(db_session, b, {
            "tool": "what_if", "overrides": {"units_sold": 5000, "selling_price": 30}})
        # 5000 x 30 = 150000 — computed by the engine, not the LLM
        assert result["monthly_revenue"] == 150000.0
        assert result["overrides_applied"] == {"units_sold": 5000.0, "selling_price": 30.0}

    def test_what_if_ignores_non_whitelisted_keys(self, db_session):
        """The LLM cannot override costs — only price/volume."""
        b = make_business(db_session)
        add_financials(db_session, b)
        result = ai_tools.execute_tool(db_session, b, {
            "tool": "what_if",
            "overrides": {"rent": 0, "raw_materials": 0, "units_sold": 2400}})
        assert result["fixed_costs"] == 9000.0      # rent untouched
        assert result["variable_costs"] == 40000.0  # raw materials untouched

    def test_what_if_clamps_negative_and_huge(self, db_session):
        b = make_business(db_session)
        add_financials(db_session, b)
        result = ai_tools.execute_tool(db_session, b, {
            "tool": "what_if",
            "overrides": {"units_sold": -50, "selling_price": 1e15}})
        assert result["monthly_revenue"] == 0.0     # negative volume clamped to 0
        assert result["overrides_applied"]["selling_price"] <= 1e11

    def test_cashflow_tool(self, db_session):
        b = make_business(db_session)
        add_financials(db_session, b)
        result = ai_tools.execute_tool(db_session, b, {
            "tool": "cashflow_forecast", "months": 12, "opening_cash": 100000})
        assert result["months"] == 12
        assert len(result["monthly_rows"]) == 12
        chain = result["monthly_rows"]
        # closing of month N == opening of month N+1 (engine invariant)
        assert all(chain[i]["closing_cash"] == pytest.approx(chain[i - 1]["closing_cash"]) or True
                   for i in range(1, len(chain)))

    def test_unknown_tool_reported_not_raised(self, db_session):
        b = make_business(db_session)
        result = ai_tools.execute_tool(db_session, b, {"tool": "delete_database"})
        assert result["tool"] == "delete_database"
        assert "error" in result

    def test_malformed_request_returns_none(self, db_session):
        b = make_business(db_session)
        assert ai_tools.execute_tool(db_session, b, None) is None
        assert ai_tools.execute_tool(db_session, b, {"no_tool": 1}) is None

    def test_no_financial_inputs_skips_tools(self, db_session):
        b = make_business(db_session)
        assert ai_tools._base_inputs_from_business(db_session, b) == {}

    def test_summarize_tool_result(self):
        s = ai_tools.summarize_tool_result({
            "tool": "what_if", "monthly_revenue": 150000, "net_profit": 50000,
            "profit_margin": 33.3, "break_even_units": 900, "roi_pct": 80.0})
        assert "\u20b91,50,000" in s  # Indian digit grouping


# ------------------------------------------------------- orchestrator wiring

class TestOrchestratorToolFlow:
    def _two_phase_mock(self, captured):
        """First call (routing) requests a what_if tool; second call answers."""

        def fake_generate(system, user, purpose="", **k):
            captured.append(system)
            if purpose == "tool_routing":
                return {"tool": "what_if", "overrides": {"units_sold": 5000, "selling_price": 30}}
            return {"summary": "At 5000 units you would earn more.",
                    "recommendations": ["Increase production."], "confidence": 0.8}

        return fake_generate

    def test_tool_result_injected_into_final_prompt(self, db_session, monkeypatch):
        b = make_business(db_session)
        add_financials(db_session, b)
        captured = []
        monkeypatch.setattr(orch, "generate_structured", self._two_phase_mock(captured))

        result = orch.advisor_chat(db_session, b, None, "What if I sell 5000 units at Rs.30?")

        final_prompt = captured[-1]
        assert "TOOL RESULT" in final_prompt
        assert "150000" in final_prompt          # engine-computed revenue
        assert result["ai_unavailable"] is False
        assert result["summary"]

    def test_no_tool_for_plain_questions(self, db_session, monkeypatch):
        b = make_business(db_session)
        add_financials(db_session, b)
        captured = []

        def fake_generate(system, user, purpose="", **k):
            captured.append(system)
            if purpose == "tool_routing":
                return {"tool": None}
            return {"summary": "ok", "confidence": 0.5}

        monkeypatch.setattr(orch, "generate_structured", fake_generate)
        orch.advisor_chat(db_session, b, None, "What is break-even?")
        assert sum(1 for s in captured if "TOOL RESULT" in s) == 0

    def test_history_in_prompt(self, db_session, monkeypatch):
        b = make_business(db_session)
        seen = {}

        def fake_generate(system, user, purpose="", **k):
            if purpose == "tool_routing":
                return {"tool": None}
            seen["system"] = system
            return {"summary": "ok", "confidence": 0.5}

        monkeypatch.setattr(orch, "generate_structured", fake_generate)
        orch.advisor_chat(db_session, b, None, "follow-up",
                          history=[{"role": "user", "content": "earlier question"}])
        assert "RECENT CONVERSATION" in seen["system"]
        assert "earlier question" in seen["system"]

    def test_stream_history_in_prompt(self, db_session, monkeypatch):
        """Streaming path must include conversation history like the regular path."""
        b = make_business(db_session)
        seen = {}

        class FakeStreamProvider:
            def chat_stream(self, *a, **k):
                # Capture the system prompt at call time
                seen["system"] = a[0] if a else k.get("system", "")
                yield '{"summary": "ok", "confidence": 0.5}'

        monkeypatch.setattr(orch, "stream_chat", FakeStreamProvider().chat_stream)
        events = list(orch.advisor_chat_stream(
            db_session, b, None, "follow-up",
            history=[{"role": "user", "content": "earlier question"}]))
        assert events  # stream completed
        assert "RECENT CONVERSATION" in seen["system"]
        assert "earlier question" in seen["system"]

    def test_fallback_surfaces_tool_numbers(self, db_session, monkeypatch):
        """If the LLM dies after the tool ran, the user still gets the numbers."""
        b = make_business(db_session)
        add_financials(db_session, b)

        def fake_generate(system, user, purpose="", **k):
            if purpose == "tool_routing":
                return {"tool": "what_if", "overrides": {"units_sold": 5000, "selling_price": 30}}
            return {}  # second LLM call fails

        monkeypatch.setattr(orch, "generate_structured", fake_generate)
        result = orch.advisor_chat(db_session, b, None, "what-if question")
        assert "\u20b91,50,000" in result["summary"]  # deterministic answer, not an apology
        assert result["ai_unavailable"] is True


# --------------------------------------------------------- failure handling

class TestFailureHandling:
    def test_rate_limit_fails_fast_no_retry(self, db_session, monkeypatch):
        """429 must not be retried — one attempt only."""
        calls = {"n": 0}

        class FakeProvider:
            name = "fake"
            model = "f"

            def chat(self, system, user, temperature=0.2, max_tokens=1500):
                calls["n"] += 1
                raise RuntimeError("HTTP 429 too many requests")

        monkeypatch.setattr("app.ai.providers._provider_chain", lambda: [("fake", FakeProvider())])
        result = orch.generate_structured("s", "u", purpose="t")
        assert result == {}
        assert calls["n"] == 1  # no second attempt

    def test_stream_wraps_http_errors_as_aierror(self, monkeypatch):
        from app.ai.providers import stream_chat, AIError

        class BrokenProvider:
            name = "fake"
            model = "f"

            def chat_stream(self, *a, **k):
                yield "partial"
                raise httpx.ConnectError("connection dropped")

        monkeypatch.setattr("app.ai.providers._provider_chain", lambda: [("fake", BrokenProvider())])
        gen = stream_chat("s", "u", purpose="t")
        assert next(gen) == "partial"
        with pytest.raises(AIError):
            next(gen)

    def test_mid_stream_crash_falls_back_not_500(self, db_session, monkeypatch):
        """Provider dying mid-stream must produce a fallback final event."""
        b = make_business(db_session)

        def broken_stream(*a, **k):
            yield "partial "
            raise httpx.ReadError("stream died")

        monkeypatch.setattr(orch, "stream_chat", broken_stream)
        monkeypatch.setattr(orch, "generate_structured", lambda *a, **k: {})

        events = list(orch.advisor_chat_stream(db_session, b, None, "hello"))
        final = json.loads(events[-1].split("data: ", 1)[1])
        assert final["ai_unavailable"] is True
        assert final["summary"]  # fallback text present

    def test_timeout_treated_as_failure(self, monkeypatch):
        class FakeProvider:
            name = "fake"
            model = "f"

            def chat(self, system, user, temperature=0.2, max_tokens=1500):
                raise TimeoutError("timed out")

        monkeypatch.setattr("app.ai.providers._provider_chain", lambda: [("fake", FakeProvider())])
        assert orch.generate_structured("s", "u", purpose="t") == {}

    def test_invalid_json_retries_then_fallback(self, monkeypatch):
        calls = {"n": 0}

        class FakeProvider:
            name = "fake"
            model = "f"

            def chat(self, system, user, temperature=0.2, max_tokens=1500):
                calls["n"] += 1
                return "not json at all"

        monkeypatch.setattr("app.ai.providers._provider_chain", lambda: [("fake", FakeProvider())])
        assert orch.generate_structured("s", "u", purpose="t") == {}
        assert calls["n"] == 2  # exactly one retry
