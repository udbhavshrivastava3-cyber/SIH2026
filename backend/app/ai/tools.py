"""Read-only tools the advisor LLM can invoke.

The LLM NEVER computes numbers itself. When a question needs arithmetic beyond
the pre-computed facts (e.g. "what if I sell 3,000 units at Rs.20?"), the model
requests one of these tools; the deterministic financial engine runs the math
and the result is injected back into the prompt as authoritative facts.

Security: the LLM only ever controls *which* tool runs and *what-if overrides* —
whitelisted keys, numeric, non-negative, capped. It cannot touch the database,
the user's stored financials, or any other part of the system.
"""
from __future__ import annotations

import logging

from app.financial.engine import compute_financials, compute_cashflow, MAX_AMOUNT, inr_format

logger = logging.getLogger(__name__)

# Keys the LLM may override in what-if calculations. Everything else
# (cost structure etc.) stays anchored to the user's real inputs.
OVERRIDABLE_KEYS = ("selling_price", "units_sold")
MAX_UNITS = 1e9  # mirrors the API schema cap for units_sold

TOOL_PROMPT = """TOOLS you may request (one per reply, JSON only):
{"tool": "what_if", "overrides": {"selling_price": <number>, "units_sold": <number>}}
   -> Runs the deterministic financial engine with your overrides on top of the
      user's real inputs and returns revenue, profit, break-even, ROI, payback.
{"tool": "cashflow_forecast", "months": <3|6|12>, "opening_cash": <number>}
   -> Runs the month-by-month cash-flow forecast and reports closing cash,
      minimum cash, and any negative months.
If the user's question needs a number that is not already in the FACTS above,
you MUST use a tool instead of calculating it yourself.
If no tool is needed, do not include a "tool" key — answer directly."""


def _clamp(v, lo: float, hi: float) -> float | None:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    if f != f:  # NaN
        return None
    return max(lo, min(hi, f))


def tool_what_if(base_inputs: dict, overrides: dict) -> dict:
    """Deterministic engine run with LLM-provided price/volume overrides."""
    data = dict(base_inputs)
    applied: dict = {}
    for k in OVERRIDABLE_KEYS:
        if k in overrides:
            v = _clamp(overrides[k], 0.0, float(MAX_AMOUNT if k == "selling_price" else MAX_UNITS))
            if v is not None:
                data[k] = v
                applied[k] = v
    result = compute_financials(data).to_dict()
    # Return a compact projection — the full dict would bloat the prompt.
    return {
        "tool": "what_if",
        "overrides_applied": applied or None,
        "monthly_revenue": result["monthly_revenue"],
        "fixed_costs": result["fixed_costs"],
        "variable_costs": result["variable_costs"],
        "net_profit": result["net_profit"],
        "profit_margin": result["profit_margin"],
        "break_even_units": result["break_even_units"],
        "roi_pct": result["roi_pct"],
        "payback_months": result["payback_months"],
        "payback_never": result["payback_never"],
        "warnings": result["warnings"],
    }


def tool_cashflow_forecast(base_inputs: dict, months: int = 6, opening_cash: float | None = None) -> dict:
    """Deterministic cash-flow forecast; summarizes the engine output."""
    months = months if months in (3, 6, 12) else 6
    cash = _clamp(opening_cash, 0.0, float(MAX_AMOUNT))
    cf = compute_cashflow(base_inputs, months, cash)
    last = cf["rows"][-1]
    return {
        "tool": "cashflow_forecast",
        "months": months,
        "opening_cash_used": cash if cash is not None else base_inputs.get("initial_investment", 0),
        "closing_cash_month_" + str(months): last["closing_cash"],
        "min_closing_cash": cf["min_closing_cash"],
        "negative_months": cf["negative_months"],
        "monthly_rows": [
            {"month": r["month"], "inflow": r["cash_inflow"], "outflow": r["cash_outflow"],
             "closing_cash": r["closing_cash"], "negative": r["negative"]}
            for r in cf["rows"]
        ],
    }


def summarize_tool_result(tr: dict) -> str:
    """Human summary of a tool result, built ONLY from engine-computed numbers.

    Used when the second LLM pass fails after a successful tool run — the user
    still gets the deterministic answer instead of a generic apology.
    """
    if tr.get("error"):
        return tr["error"]
    if tr.get("tool") == "cashflow_forecast":
        months = tr.get("months", 6)
        neg = tr.get("negative_months") or []
        text = (f"Cash-flow forecast ({months} months): closing cash "
                f"{inr_format(tr.get('closing_cash_month_' + str(months)))}, "
                f"lowest point {inr_format(tr.get('min_closing_cash'))}.")
        if neg:
            text += (f" Cash runs negative in month(s) {', '.join(map(str, neg))} \u2014 "
                     "plan extra working capital.")
        return text
    return (f"Calculated with the deterministic engine: monthly revenue {inr_format(tr.get('monthly_revenue'))}, "
            f"net profit {inr_format(tr.get('net_profit'))} (margin {tr.get('profit_margin', 0)}%). "
            f"Break-even: {tr.get('break_even_units', 0)} units/month. ROI {tr.get('roi_pct', 0)}%.")


def _base_inputs_from_business(db, business) -> dict:
    """Latest persisted financial inputs for the business (all zeros if none)."""
    from app.models import FinancialInput

    fi = db.query(FinancialInput).filter(FinancialInput.business_id == business.id).first()
    if fi is None:
        return {}
    cols = ("initial_investment", "equipment", "rent", "raw_materials", "labor", "transportation",
            "utilities", "packaging", "marketing", "other_expenses", "selling_price", "units_sold")
    return {c: getattr(fi, c) for c in cols}


def execute_tool(db, business, request: dict) -> dict | None:
    """Run a tool request from the LLM. Returns the result dict, or None if the
    request is absent/malformed (malformed requests are logged, never raised)."""
    if not isinstance(request, dict) or "tool" not in request:
        return None
    name = request.get("tool")
    try:
        if name == "what_if":
            return tool_what_if(_base_inputs_from_business(db, business),
                                request.get("overrides") or {})
        if name == "cashflow_forecast":
            months = request.get("months") or 6
            try:
                months = int(months)
            except (TypeError, ValueError):
                months = 6
            return tool_cashflow_forecast(_base_inputs_from_business(db, business),
                                          months=months,
                                          opening_cash=request.get("opening_cash"))
    except Exception:  # noqa: BLE001 — a broken tool call must never 500 the chat
        logger.warning("Tool execution failed: %s", name, exc_info=True)
        return {"tool": name, "error": "Tool could not run; answer without new calculations."}
    return {"tool": name, "error": f"Unknown tool '{name}'."}
