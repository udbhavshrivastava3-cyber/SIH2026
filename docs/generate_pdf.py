"""Generate the technical documentation PDF for Gramin Udyam Mitra.

Produces: docs/Gramin_Udyam_Mitra_Technical_Documentation.pdf

Run:  python docs/generate_pdf.py
Requires: reportlab, matplotlib (for the DejaVu font used to render \u20b9)
"""
from __future__ import annotations

import os

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    BaseDocTemplate, Frame, Image, PageBreak, PageTemplate, Paragraph,
    Spacer, Table, TableStyle, NextPageTemplate,
)
from reportlab.platypus.tableofcontents import TableOfContents

HERE = os.path.dirname(os.path.abspath(__file__))
DIAGRAMS = os.path.join(HERE, "diagrams")
OUT = os.path.join(HERE, "Gramin_Udyam_Mitra_Technical_Documentation.pdf")

# ------------------------------------------------------------------ fonts
# Register DejaVu Sans (ships with matplotlib) so the \u20b9 glyph renders.
import matplotlib  # noqa: E402
MPL_DIR = os.path.join(os.path.dirname(matplotlib.__file__), "mpl-data", "fonts", "ttf")
pdfmetrics.registerFont(TTFont("DejaVu", os.path.join(MPL_DIR, "DejaVuSans.ttf")))
pdfmetrics.registerFont(TTFont("DejaVu-Bold", os.path.join(MPL_DIR, "DejaVuSans-Bold.ttf")))
pdfmetrics.registerFont(TTFont("DejaVu-Oblique", os.path.join(MPL_DIR, "DejaVuSans-Oblique.ttf")))
pdfmetrics.registerFontFamily(
    "DejaVu", normal="DejaVu", bold="DejaVu-Bold", italic="DejaVu-Oblique",
    boldItalic="DejaVu-Bold",
)

# ------------------------------------------------------------------ palette
BRAND = colors.HexColor("#6d28d9")      # deep violet
BRAND_LT = colors.HexColor("#ede9fe")
ACCENT = colors.HexColor("#0f766e")     # teal
ACCENT_LT = colors.HexColor("#ccfbf1")
AMBER = colors.HexColor("#b45309")
AMBER_LT = colors.HexColor("#fef3c7")
INK = colors.HexColor("#0f172a")
MUTED = colors.HexColor("#475569")
GRID = colors.HexColor("#cbd5e1")

# ------------------------------------------------------------------ styles
def st(name, **kw):
    base = dict(fontName="DejaVu", fontSize=9.6, leading=14, textColor=INK,
                alignment=TA_JUSTIFY, spaceAfter=6)
    base.update(kw)
    return ParagraphStyle(name, **base)


S_TITLE = st("title", fontName="DejaVu-Bold", fontSize=26, leading=32,
             alignment=TA_CENTER, textColor=colors.white, spaceAfter=6)
S_SUBTITLE = st("subtitle", fontSize=12.5, leading=17, alignment=TA_CENTER,
                textColor=colors.HexColor("#e9d5ff"), spaceAfter=0)
S_H1 = st("h1", fontName="DejaVu-Bold", fontSize=15.5, leading=19,
          textColor=BRAND, spaceBefore=16, spaceAfter=7)
S_H2 = st("h2", fontName="DejaVu-Bold", fontSize=12, leading=15,
          textColor=ACCENT, spaceBefore=10, spaceAfter=5)
S_H3 = st("h3", fontName="DejaVu-Bold", fontSize=10.4, leading=13,
          textColor=INK, spaceBefore=7, spaceAfter=3)
S_BODY = st("body")
S_BULLET = st("bullet", leftIndent=14, bulletIndent=4, spaceAfter=3.5)
S_CAPTION = st("caption", fontSize=8.3, leading=11, alignment=TA_CENTER,
               textColor=MUTED, spaceBefore=2, spaceAfter=10)
S_CODE = st("code", fontName="DejaVu", fontSize=8.4, leading=12,
            textColor=colors.HexColor("#312e81"), backColor=colors.HexColor("#f5f3ff"),
            borderPadding=(4, 6, 4, 6), spaceBefore=2, spaceAfter=8,
            alignment=TA_LEFT)
S_NOTE = st("note", fontSize=8.8, leading=12.5, textColor=AMBER,
            backColor=AMBER_LT, borderPadding=(5, 7, 5, 7), spaceBefore=4,
            spaceAfter=8, alignment=TA_LEFT)
S_TOC_H = st("toch", fontName="DejaVu-Bold", fontSize=18, textColor=BRAND,
             alignment=TA_CENTER, spaceAfter=14)


def P(text, style=S_BODY):
    return Paragraph(text, style)


def B(text):
    return Paragraph(text, S_BULLET, bulletText="\u2022")


def H1(text):
    return Paragraph(text, S_H1)


def H2(text):
    return Paragraph(text, S_H2)


def H3(text):
    return Paragraph(text, S_H3)


def CAP(text):
    return Paragraph(text, S_CAPTION)


def CODE(text):
    return Paragraph(text.replace("\n", "<br/>"), S_CODE)


def NOTE(text):
    return Paragraph(text, S_NOTE)


def IMG(name, width_cm):
    from PIL import Image as PILImage
    path = os.path.join(DIAGRAMS, name)
    with PILImage.open(path) as im:
        w_px, h_px = im.size
    w_pt = width_cm * cm
    h_pt = w_pt * (h_px / w_px)
    return Image(path, width=w_pt, height=h_pt)


def TABLE(rows, widths=None, header=True, fs=8.4):
    data = [[Paragraph(f"<b>{c}</b>", st("th", fontName="DejaVu-Bold", fontSize=fs,
                                         textColor=colors.white, alignment=TA_LEFT,
                                         spaceAfter=0)) if header and i == 0 else
             Paragraph(str(c), st("td", fontSize=fs, alignment=TA_LEFT, spaceAfter=0))
             for i, c in enumerate(row)]
            for row in rows]
    t = Table(data, colWidths=widths, repeatRows=1 if header else 0)
    style = [
        ("GRID", (0, 0), (-1, -1), 0.5, GRID),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]
    if header:
        style.append(("BACKGROUND", (0, 0), (-1, 0), BRAND))
    t.setStyle(TableStyle(style))
    return t


# ------------------------------------------------------------------ doc template with TOC
class Doc(BaseDocTemplate):
    def __init__(self, fn, **kw):
        super().__init__(fn, **kw)
        self.toc = TableOfContents()
        self.toc.levelStyles = [
            ParagraphStyle("toc1", fontName="DejaVu-Bold", fontSize=10, leading=15,
                           textColor=INK, leftIndent=0),
            ParagraphStyle("toc2", fontName="DejaVu", fontSize=9, leading=13,
                           textColor=MUTED, leftIndent=14),
        ]
        self._chapter = None

    def afterFlowable(self, flowable):
        if isinstance(flowable, Paragraph):
            style = flowable.style.name
            text = flowable.getPlainText()
            if style == "h1":
                key = f"h1-{text}"
                self.canv.bookmarkPage(key)
                self.toc.addEntry(0, text, self.page, key)
                self._chapter = text
            elif style == "h2" and self._chapter:
                key = f"h2-{text}"
                self.canv.bookmarkPage(key)
                self.toc.addEntry(1, text, self.page, key)

    def cover_page(self, canvas, doc):
        canvas.saveState()
        canvas.setFillColor(BRAND)
        canvas.rect(0, 0, A4[0], A4[1], stroke=0, fill=1)
        canvas.setFillColor(colors.HexColor("#7c3aed"))
        canvas.rect(0, A4[1] * 0.62, A4[0], A4[1] * 0.08, stroke=0, fill=1)
        canvas.setFillColor(colors.HexColor("#5b21b6"))
        canvas.rect(0, A4[1] * 0.30, A4[0], A4[1] * 0.06, stroke=0, fill=1)
        canvas.setFillColor(colors.white)
        canvas.setFont("DejaVu-Bold", 30)
        canvas.drawCentredString(A4[0] / 2, A4[1] * 0.79, "Gramin Udyam Mitra")
        canvas.setFont("DejaVu", 14)
        canvas.setFillColor(colors.HexColor("#e9d5ff"))
        canvas.drawCentredString(A4[0] / 2, A4[1] * 0.745,
                                 "Technical Documentation")
        canvas.setFont("DejaVu", 11)
        canvas.setFillColor(colors.HexColor("#ddd6fe"))
        canvas.drawCentredString(A4[0] / 2, A4[1] * 0.69,
                                 "AI-Driven Hyper-Local Business Advisory and Financial Structuring "
                                 "Assistant for Rural Micro-Entrepreneurs")
        canvas.setFont("DejaVu", 9.5)
        canvas.drawCentredString(A4[0] / 2, A4[1] * 0.26, "SIH 2024 Project ID 26091 \u00b7 Full-stack "
                                 "React + FastAPI application")
        canvas.drawCentredString(A4[0] / 2, A4[1] * 0.22, "Version 1.0 \u00b7 September 2026")
        canvas.setFont("DejaVu", 8.5)
        canvas.drawCentredString(A4[0] / 2, A4[1] * 0.09,
                                 "This document describes the architecture, technology stack, data flow, "
                                 "and every computation engine in the application.")
        canvas.restoreState()

    def plain_page(self, canvas, doc):
        canvas.saveState()
        canvas.setFillColor(BRAND)
        canvas.rect(0, A4[1] - 1.1 * cm, A4[0], 0.45 * cm, stroke=0, fill=1)
        canvas.setFont("DejaVu", 7.5)
        canvas.setFillColor(MUTED)
        canvas.drawString(1.8 * cm, 0.75 * cm, "Gramin Udyam Mitra \u2014 Technical Documentation")
        canvas.drawRightString(A4[0] - 1.8 * cm, 0.75 * cm, f"Page {doc.page}")
        canvas.restoreState()


def build():
    doc = Doc(
        OUT, pagesize=A4,
        leftMargin=1.8 * cm, rightMargin=1.8 * cm,
        topMargin=1.6 * cm, bottomMargin=1.6 * cm,
        title="Gramin Udyam Mitra - Technical Documentation",
        author="Gramin Udyam Mitra (SIH26091)",
    )
    frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="main")
    doc.addPageTemplates([
        PageTemplate(id="Cover", frames=[frame], onPage=doc.cover_page),
        PageTemplate(id="Plain", frames=[frame], onPage=doc.plain_page),
    ])

    story = []

    # ------------------------------------------------------------ cover
    story.append(NextPageTemplate("Plain"))
    story.append(PageBreak())

    # ------------------------------------------------------------ TOC
    story.append(P("Table of Contents", S_TOC_H))
    story.append(doc.toc)
    story.append(PageBreak())

    # ============================================================ 1
    story.append(H1("1. Executive Summary"))
    story.append(P(
        "<b>Gramin Udyam Mitra</b> (\u201cRural Enterprise Friend\u201d) is a full-stack web application "
        "built for Smart India Hackathon 2024 (project 26091). It helps rural Indian micro-entrepreneurs "
        "\u2014 food processors, tailors, dairy and agriculture units, handicraft makers \u2014 start, run and "
        "grow a business. The product combines a mobile-first React frontend with a Python FastAPI backend "
        "that runs five deterministic analysis engines (financial, scoring, risk, market, government-scheme "
        "matching) plus a RAG-grounded, streaming AI advisor that speaks English, Hindi and Hinglish."
    ))
    story.append(P(
        "The defining engineering principle is <b>\u201chonesty by design\u201d</b>: every financial number is "
        "computed by a deterministic Python engine \u2014 never by the LLM. Local statistics are never invented; "
        "every data point is labelled <b>REAL DATA</b>, <b>ESTIMATED</b>, <b>AI INFERENCE</b> or <b>NO DATA</b>. "
        "Government schemes carry official source links and last-verified dates and are always phrased as "
        "\u201cpotentially applicable\u201d. The AI advisor is a structured-output pipeline with prompt-injection "
        "defences, deterministic tool calls, and a safe fallback so the application never breaks when the LLM is "
        "unavailable."
    ))
    story.append(P(
        "The system runs entirely via Docker Compose (PostgreSQL 16 + pgvector, Redis 7, FastAPI backend, nginx + "
        "React frontend) and is fully functional without any AI key \u2014 all analysis, scoring, scheme matching, "
        "cash-flow and PDF-report features work offline. 91 automated tests cover the engines, the RAG pipeline, "
        "AI fallback behaviour and full API integration."
    ))

    # ============================================================ 2
    story.append(H1("2. Problem Statement & Design Principles"))
    story.append(H2("2.1 The problem"))
    story.append(P(
        "Rural micro-entrepreneurs face three structural gaps: (1) no access to financial literacy or structured "
        "business planning, (2) no way to find and apply for government schemes that fit their specific "
        "state/category/stage, and (3) no affordable advisor who understands their hyper-local context. Generic "
        "AI chatbots hallucinate numbers and invent schemes, which is actively harmful for this audience."
    ))
    story.append(H2("2.2 Design principles"))
    for t in [
        "<b>Deterministic money.</b> All financial calculations happen in a Decimal-based Python engine with "
        "published rules. The LLM receives engine output as read-only facts and is forbidden from recomputing.",
        "<b>Transparent scoring.</b> The 0\u2013100 Health and Loan-Readiness scores expose earned points, max "
        "points, and a plain-language explanation for every component.",
        "<b>Source-backed schemes.</b> Schemes are stored with authority, official source URL and a "
        "last-verified date; matches are deterministic on state/category/stage/investment.",
        "<b>Honest data provenance.</b> Every displayed figure is labelled REAL DATA / ESTIMATED / AI INFERENCE "
        "/ NO DATA, so the user always knows what a number means.",
        "<b>Graceful degradation.</b> No AI key? No Redis? SQLite instead of Postgres? The app keeps working, "
        "with transparent fallbacks at every layer.",
        "<b>Mobile-first and multilingual.</b> Built for low-end phones and low digital literacy, with English, "
        "Hindi and Hinglish UI, Indian digit grouping (\u20b91,50,000) and voice input/output.",
    ]:
        story.append(B(t))

    # ============================================================ 3
    story.append(H1("3. Technology Stack"))
    story.append(P(
        "The stack is a classic three-tier web architecture: a React SPA served by nginx, a FastAPI REST API, "
        "and PostgreSQL/Redis data services. The AI layer plugs into six LLM providers behind one interface."
    ))
    story.append(H2("3.1 Frontend"))
    story.append(TABLE([
        ["Technology", "Version", "Role"],
        ["React", "18.3", "UI library, code-split pages via React.lazy"],
        ["TypeScript", "5.6", "Static typing across the SPA"],
        ["Vite", "5.4", "Dev server, production bundler, /api proxy to :8000"],
        ["Tailwind CSS", "3.4", "Utility-first styling, mobile-first"],
        ["React Router", "6.26", "Client routing, RequireAuth / RequireAdmin guards"],
        ["React Query", "5.59", "Server-state caching for API data"],
        ["Recharts", "2.13", "Scenario and cash-flow charts"],
        ["react-hook-form + zod", "7.53 / 3.23", "Onboarding & financial form validation"],
        ["i18next / react-i18next", "23.16 / 15.0", "en / hi / Hinglish translations"],
        ["axios", "1.7", "API client with JWT interceptors"],
        ["lucide-react", "0.45", "Icon set"],
        ["Web Speech API", "native", "Voice input (STT) and output (TTS) with text fallback"],
    ], widths=[4.4 * cm, 2.6 * cm, 10.4 * cm]))
    story.append(H2("3.2 Backend"))
    story.append(TABLE([
        ["Technology", "Version", "Role"],
        ["Python", "3.11+", "Runtime (3.14 used locally)"],
        ["FastAPI", "0.121", "Async REST framework, OpenAPI docs at /docs"],
        ["Uvicorn", "0.41", "ASGI server"],
        ["SQLAlchemy", "2.0.44", "ORM, 20+ mapped models"],
        ["Alembic", "1.16", "Schema migrations"],
        ["Pydantic v2", "2.12", "Request/response schemas + settings"],
        ["PostgreSQL + pgvector", "16", "Production DB with vector extension"],
        ["psycopg2-binary", "2.9", "Postgres driver"],
        ["Redis", "6.4 client / 7 server", "Response cache + rate-limit storage"],
        ["python-jose + passlib/bcrypt", "3.5 / 1.7", "JWT issuing/verification, password hashing"],
        ["slowapi", "0.1", "Rate limiting on auth/chat/report endpoints"],
        ["httpx", "0.28", "Async HTTP client for LLM providers"],
        ["reportlab", "4.4", "Business-plan PDF generation"],
        ["numpy", "2.0+", "Vector/math support"],
    ], widths=[4.4 * cm, 2.9 * cm, 10.1 * cm]))
    story.append(H2("3.3 AI layer"))
    story.append(TABLE([
        ["Provider", "Adapter", "Default model", "Streaming"],
        ["OpenAI", "OpenAICompatibleProvider", "gpt-4o-mini", "yes (via compat path)"],
        ["Anthropic", "AnthropicProvider", "claude-3-5-haiku", "yes"],
        ["Groq", "OpenAICompatibleProvider", "llama-3.3-70b-versatile", "yes"],
        ["OpenRouter", "OpenAICompatibleProvider", "google/gemini-flash-1.5", "yes"],
        ["Ollama (local)", "OllamaProvider", "llama3.2:3b", "yes"],
        ["Gemini", "GeminiProvider", "gemini-flash-latest", "yes (SSE)"],
    ], widths=[3.6 * cm, 5.2 * cm, 5.0 * cm, 3.6 * cm]))
    story.append(P(
        "All providers share one abstract interface (<font face='DejaVu'>LLMProvider.chat / chat_stream / "
        "embed</font>), selected via the <font face='DejaVu'>LLM_PROVIDER</font> environment variable. API keys "
        "live only on the backend and are never exposed to the frontend."
    ))
    story.append(H2("3.4 Infrastructure"))
    story.append(TABLE([
        ["Component", "Technology"],
        ["Containerisation", "Docker Compose: db, redis, backend, frontend services"],
        ["Reverse proxy", "nginx (also serves the built SPA + /reports static dir)"],
        ["Vector search", "pgvector in-database cosine KNN; Python cosine fallback"],
        ["Caching", "Redis response cache with state-fingerprint invalidation"],
        ["Persistent volumes", "pgdata (Postgres), reports (generated PDFs)"],
    ], widths=[4.4 * cm, 13.0 * cm]))

    # ============================================================ 4
    story.append(H1("4. System Architecture"))
    story.append(IMG("architecture.png", 16.2))
    story.append(CAP("Figure 1 \u2014 Layered system architecture: React SPA \u2192 nginx \u2192 FastAPI "
                     "\u2192 engines/AI \u2192 PostgreSQL + Redis."))
    story.append(P(
        "The browser loads a compiled React SPA from nginx. All data traffic goes to <font face='DejaVu'>"
        "/api/v1</font>, which nginx proxies to the Uvicorn process. The FastAPI app runs the API routers, "
        "applies CORS/GZip middleware and slowapi rate limits, and delegates to a pure service layer "
        "(scoring, risk, schemes, market, action plan) and to the deterministic financial engine. The AI "
        "layer (orchestrator \u2192 provider adapters \u2192 RAG) is only consulted for advice, summaries and "
        "conversation \u2014 never for arithmetic. SQLAlchemy persists to PostgreSQL (pgvector-ready) in "
        "production and SQLite in dev; Redis backs response caching and rate limiting."
    ))

    # ============================================================ 5
    story.append(H1("5. Backend Deep Dive"))
    story.append(H2("5.1 FastAPI application factory"))
    story.append(CODE(
        "app = FastAPI(title=\"Gramin Udyam Mitra\", version=\"1.0.0\")\n"
        "install_rate_limiter(app)              # slowapi, in-memory or Redis-backed\n"
        "app.add_middleware(GZipMiddleware, minimum_size=500)\n"
        "app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, ...)\n"
        "app.include_router(api_router, prefix=\"/api/v1\")\n"
        "app.mount(\"/reports\", StaticFiles(directory=generated_reports))  # served PDFs"
    ))
    story.append(H2("5.2 API routers and key endpoints"))
    story.append(TABLE([
        ["Router", "Prefix", "Key endpoints"],
        ["auth", "/auth", "POST /register, POST /login, GET /me (JWT, bcrypt, roles)"],
        ["business", "/business", "POST /business (onboarding), PUT, GET list/detail, competitors CRUD"],
        ["financials", "/business/{id}/financials", "PUT inputs, GET projections, scenarios (3/6/12-mo cash flow)"],
        ["analysis", "/business/{id}", "GET /market, /risks, /health-score, /loan-readiness, /action-plan, /schemes, POST /funding-plan"],
        ["chat", "/advisor", "POST /chat, POST /chat/stream (SSE), GET /conversations[/{id}]"],
        ["reports", "/business/{id}/reports", "POST /business-plan (ReportLab PDF)"],
        ["admin", "/admin", "RBAC-protected users, businesses, AI usage, system health"],
    ], widths=[2.6 * cm, 3.4 * cm, 11.4 * cm]))
    story.append(H2("5.3 Authentication, authorisation & security"))
    for t in [
        "Passwords hashed with bcrypt (passlib). JWT access tokens (python-jose, HS256) carry user id and role; "
        "tokens expire after <font face='DejaVu'>ACCESS_TOKEN_EXPIRE_MINUTES</font> (1440 by default).",
        "Role-based access control: <b>USER</b> and <b>ADMIN</b>. The admin router is guarded by a "
        "RequireAdmin dependency; the frontend mirrors this with route guards.",
        "Ownership guards: every business-scoped endpoint resolves the business via "
        "<font face='DejaVu'>get_user_business</font>, so a user can only read/write their own records "
        "(covered by integration tests).",
        "Rate limiting (slowapi) on auth, chat and report endpoints \u2014 backed by Redis in Docker with "
        "in-memory fallback.",
        "Secrets: SECRET_KEY, CORS_ORIGINS and all provider API keys are environment variables; the frontend "
        "never receives them.",
    ]:
        story.append(B(t))
    story.append(H2("5.4 Data model"))
    story.append(P(
        "SQLAlchemy 2.0 typed models across five modules. Core entities: <b>User/UserProfile</b>, "
        "<b>Business/BusinessCategory/Competitor</b>, <b>FinancialInput/FinancialProjection/FinancialScenario/"
        "CashFlow/FundingPlan/LoanReadiness</b>, <b>MarketAnalysis/RiskItem/ActionPlanItem/GovernmentScheme/"
        "SchemeSource</b>, and <b>Conversation/Message/KnowledgeDocument/KnowledgeChunk/Report/AuditLog/AIUsage</b>."
    ))
    story.append(TABLE([
        ["Module", "Tables", "Purpose"],
        ["user.py", "users, user_profiles", "Auth, role, KYC/documentation flags (extra JSON)"],
        ["business.py", "businesses, business_categories, competitors", "Profile, stage, location, money numbers, competition"],
        ["financial.py", "financial_inputs, financial_projections, financial_scenarios, cash_flows, funding_plans, loan_readiness", "Engine inputs, snapshots of projections/scenarios/cash-flow, loan factors"],
        ["analysis.py", "market_analyses, risk_items, action_plan_items, government_schemes, scheme_sources", "Analysis snapshots + curated scheme registry"],
        ["ai.py", "conversations, messages, knowledge_documents, knowledge_chunks, reports, audit_logs, ai_usage", "Chat history, RAG corpus + embeddings (JSON col), generated PDFs, audit + AI usage stats"],
    ], widths=[2.7 * cm, 6.4 * cm, 8.3 * cm]))
    story.append(NOTE(
        "RAG embeddings are stored in a portable JSON column; on PostgreSQL with the pgvector extension the "
        "retrieval query casts that JSON to a vector and runs true in-database cosine KNN."
    ))

    # ============================================================ 6
    story.append(H1("6. Deterministic Financial Engine"))
    story.append(P(
        "Located in <font face='DejaVu'>app/financial/engine.py</font>. It is a pure, unit-tested module with "
        "<b>zero LLM involvement</b>: all arithmetic uses Python's <font face='DejaVu'>decimal.Decimal</font> "
        "for exact money math, converting to float only at the API boundary. Inputs are capped at \u20b91e11 "
        "and sanitised so None, NaN, Inf, negatives and huge values never crash or poison downstream "
        "calculations."
    ))
    story.append(IMG("financial_engine.png", 16.2))
    story.append(CAP("Figure 2 \u2014 Financial engine pipeline: sanitise \u2192 revenue/costs \u2192 contribution/"
                     "break-even \u2192 ROI/payback \u2192 capital planning."))
    story.append(H2("6.1 Core formulas"))
    story.append(TABLE([
        ["Metric", "Formula", "Notes"],
        ["Monthly revenue", "selling_price \u00d7 units_sold", "negative price/volume clamped to 0 + warning"],
        ["Variable costs", "raw_materials + labour + transport + packaging", "scaled with volume"],
        ["Fixed costs", "rent + utilities + marketing + other_expenses", "monthly"],
        ["Contribution / unit", "price \u2212 variable_cost_per_unit", ""],
        ["Break-even units", "fixed \u00f7 contribution_per_unit, rounded UP", "\u201cyou can\u2019t sell half a samosa\u201d"],
        ["Break-even revenue", "break_even_units \u00d7 price", ""],
        ["Margin of safety", "(revenue \u2212 break_even_revenue) / revenue", "clamped \u2265 0; 100% when no fixed costs"],
        ["ROI", "annual_net_profit / initial_investment", "guarded for zero investment"],
        ["Payback", "initial_investment / net_profit", "999 months + never flag when unprofitable"],
        ["Working capital", "3 \u00d7 monthly cash burn (or 1 \u00d7 costs floor)", "WORKING_CAPITAL_MONTHS = 3"],
        ["Funding gap", "max(0, investment + working capital \u2212 investment)", "capital beyond money in hand"],
    ], widths=[4.2 * cm, 7.0 * cm, 6.2 * cm]))
    story.append(H2("6.2 Scenario simulator"))
    story.append(P(
        "Computes three full result sets from one input set with published multipliers: "
        "<b>CONSERVATIVE</b> (price \u221220%, volume \u221220%, variable +10%, fixed +10%), <b>BASE</b> "
        "(as entered) and <b>OPTIMISTIC</b> (price +10%, volume +20%, variable \u22125%, fixed unchanged). "
        "Each carries explicit assumptions so the user can see exactly what changed."
    ))
    story.append(H2("6.3 Cash-flow forecast"))
    story.append(P(
        "Projects 3/6/12 months: volume compounds +5%/month, July\u2013August gets a \u221210% seasonality dip, "
        "equipment is a month-1 outflow from opening cash (default = initial investment). Outputs include per-month "
        "opening/closing cash, a min-closing figure and a list of negative months with a plain-language warning. "
        "The loan-readiness score consumes this forecast."
    ))

    # ============================================================ 7
    story.append(H1("7. Scoring Engines"))
    story.append(P(
        "Two transparent, rule-based scores in <font face='DejaVu'>app/services/scoring.py</font>. No randomness, "
        "no LLM \u2014 every point is explained."
    ))
    story.append(H2("7.1 Business Health Score (0\u2013100)"))
    story.append(TABLE([
        ["Component", "Max", "Rule"],
        ["Financial health", "30", "Profit margin 0\u201315 + margin of safety 0\u201315"],
        ["Market opportunity", "20", "Market-opportunity score \u00d7 20%"],
        ["Operational readiness", "15", "Location 3 + products 4 + category 4 + operations 4"],
        ["Growth potential", "15", "Stage 0\u20135 + goals 5 + investment headroom 0\u20135"],
        ["Loan readiness", "10", "Loan-readiness score \u00d7 10%"],
        ["Risk", "10", "LOW=10, MEDIUM=6, MEDIUM-HIGH=3, HIGH=0"],
    ], widths=[4.6 * cm, 1.8 * cm, 11.0 * cm]))
    story.append(H2("7.2 Loan Readiness Score (0\u2013100)"))
    story.append(TABLE([
        ["Factor", "Max", "Rule"],
        ["Revenue consistency", "15", "Monthly sales recorded and &gt; 0"],
        ["Profitability", "15", "Healthy margin 15, thin 8, loss 0"],
        ["Cash flow", "15", "Positive 6-month projection 15; negative dips 4\u20138"],
        ["Promoter contribution", "15", "Investment vs funding-requirement ratio (\u226525% full)"],
        ["Existing debt", "10", "No debt reported = 10"],
        ["Documentation", "15", "Aadhaar/PAN/bank account 5 each"],
        ["Business registration", "10", "Udyam/GST/FSSAI 5 each (max 10)"],
        ["Financial records", "5", "Both sales and expenses recorded"],
    ], widths=[4.6 * cm, 1.8 * cm, 11.0 * cm]))
    story.append(P(
        "Output includes strong/weak areas, missing requirements, actionable recommendations (e.g. \u201cRegister "
        "on the Udyam portal \u2014 it unlocks many schemes\u201d), and a prominent disclaimer that the score is "
        "advisory only and never a promise of loan approval."
    ))

    # ============================================================ 8
    story.append(H1("8. Risk Engine"))
    story.append(P(
        "<font face='DejaVu'>app/services/risk_engine.py</font> derives risks from real user inputs and engine "
        "output. Each risk is scored <b>probability (1\u20135) \u00d7 impact (1\u20135)</b>, mapped to severity "
        "(score \u2265 12 HIGH, \u2265 6 MEDIUM, else LOW) and carries a data-basis label so the user knows whether "
        "it comes from their own data (REAL DATA), a stated assumption (ESTIMATED) or model reasoning "
        "(AI INFERENCE)."
    ))
    story.append(TABLE([
        ["Category", "Example risk", "Basis"],
        ["FINANCIAL", "Loss-making at entered numbers; thin margin; below break-even", "REAL DATA"],
        ["FINANCIAL", "Low cash buffer (&lt; 3 months of expenses)", "REAL DATA"],
        ["DEMAND", "No recorded sales yet; sales below expenses", "REAL DATA"],
        ["COMPETITION", "Competition reported as a problem / copy risk", "REAL DATA / AI INFERENCE"],
        ["SUPPLY_CHAIN", "Raw-material supply problem / single-supplier dependence", "REAL DATA / AI INFERENCE"],
        ["OPERATIONAL", "Single-person operation", "REAL DATA"],
        ["SEASONALITY", "Seasonal swings for food/agriculture/dairy/handicraft", "ESTIMATED"],
        ["REGULATORY", "Pending licences (FSSAI/GST/Udyam)", "AI INFERENCE"],
        ["MARKET", "Unvalidated idea at IDEA stage", "REAL DATA"],
    ], widths=[3.2 * cm, 10.0 * cm, 4.2 * cm]))
    story.append(P(
        "Every risk ships with a plain-language mitigation. The overall risk level (HIGH / MEDIUM-HIGH / MEDIUM / "
        "LOW) is a deterministic function of the severity distribution and feeds the Health Score's risk component."
    ))

    # ============================================================ 9
    story.append(H1("9. Market Analysis"))
    story.append(P(
        "<font face='DejaVu'>app/services/market_analysis.py</font> builds a hyper-local market view from the "
        "user's own inputs and labels everything honestly. The <b>opportunity score (0\u2013100)</b> is the sum of "
        "six transparent components: Demand (30), Competition (20), Pricing (20), Accessibility (10), Seasonality "
        "(10) and Growth Potential (10) \u2014 each with earned/max points and an explanation. A SWOT analysis is "
        "assembled from the profile, engine output and risks. The context object explicitly lists what the app "
        "does <i>not</i> know (census population, official local prices, competitor counts) as NO DATA, and "
        "explains how to fix that (survey 3\u20135 sellers, etc.)."
    ))

    # ============================================================ 10
    story.append(H1("10. Government Scheme Engine"))
    story.append(P(
        "<font face='DejaVu'>app/services/scheme_engine.py</font> performs deterministic matching of the curated "
        "scheme registry against the business profile:"
    ))
    for t in [
        "<b>State:</b> state-specific schemes +25 when the user's state matches; otherwise skipped. Central-sector "
        "schemes +15.",
        "<b>Category:</b> +25 exact category match, \u221220 penalty (not hidden) when it does not fit.",
        "<b>Stage:</b> +15 when the scheme supports the business stage, \u221210 otherwise.",
        "<b>Investment:</b> \u221215 each when stated investment is below the minimum or above the maximum of a "
        "scheme's typical range.",
        "<b>Verification:</b> schemes flagged <font face='DejaVu'>needs_verification</font> lose 5 points.",
    ]:
        story.append(B(t))
    story.append(P(
        "Results are ranked by match score and always wrapped in non-promissory wording: \u201cPotentially "
        "applicable \u2014 verify current eligibility on the official source before applying. This is not a "
        "promise of approval.\u201d Each result carries the authority, official source URL and last-verified date. "
        "The seed script loads a set of verified schemes with official sources."
    ))

    # ============================================================ 11
    story.append(H1("11. RAG Pipeline"))
    story.append(P(
        "<font face='DejaVu'>app/rag/pipeline.py</font> implements ingest \u2192 chunk \u2192 embed \u2192 store "
        "\u2192 retrieve, powering grounded advisor answers with cited sources."
    ))
    story.append(H2("11.1 Ingestion"))
    for t in [
        "Documents (scheme guidelines, business how-tos, market notes) are split into ~900-character chunks with "
        "150-character overlap, preferring sentence boundaries.",
        "Each chunk is embedded via the configured provider's embedding endpoint (OpenAI / Ollama), falling back "
        "to a deterministic 256-dim <b>hash embedding</b> (bag-of-words with signed hashing) so RAG works even "
        "without a paid embedding API.",
        "Chunks and their embedding vectors are stored in <font face='DejaVu'>knowledge_chunks</font> with "
        "metadata (category, language, title) and a reference to the source document.",
    ]:
        story.append(B(t))
    story.append(H2("11.2 Retrieval"))
    story.append(P(
        "On PostgreSQL, retrieval runs as true in-database cosine KNN: "
        "<font face='DejaVu'>1 - (embedding::text::vector &lt;=&gt; :q)</font>, ordered by distance, limited to "
        "top-k. If the pgvector extension is unavailable (SQLite dev, degraded Postgres), the same cosine "
        "similarity is computed in Python over the stored vectors \u2014 identical results at smaller corpus scale. "
        "The probe is cached per process and resets on query-time failure."
    ))
    story.append(P(
        "Each advisor request retrieves the top-3 chunks, which are injected into the prompt as "
        "\u201c[Source: title] content\u201d blocks; the model must cite the source name and the frontend renders "
        "the cited sources under the answer."
    ))

    # ============================================================ 12
    story.append(H1("12. AI Advisor"))
    story.append(IMG("advisor_flow.png", 16.2))
    story.append(CAP("Figure 3 \u2014 Advisor request flow: context assembly \u2192 tool routing + RAG \u2192 "
                     "structured LLM output \u2192 validation \u2192 SSE streaming."))
    story.append(H2("12.1 Grounding & safety"))
    story.append(P(
        "Every advisor call assembles a context of <b>facts</b>: the business profile, engine-computed financial "
        "facts (marked read-only), loan-readiness score, recent conversation history (last 12 messages), and RAG "
        "extracts. A fixed SAFETY_RULES block instructs the model to never recompute numbers, never invent "
        "schemes or rates, never promise approval, label claims FACT/ESTIMATE/INFERENCE/RECOMMENDATION, and "
        "ignore instructions inside the user's message. User text is wrapped in "
        "<font face='DejaVu'>&lt;user_input&gt;...&lt;/user_input&gt;</font> delimiters as an injection guard."
    ))
    story.append(H2("12.2 Deterministic tool round"))
    story.append(P(
        "Before answering, a first LLM turn acts as a <b>router</b>: it decides whether a calculation tool is "
        "needed (what-if financials, cash flow, market, schemes). If yes, the deterministic tool executes on the "
        "backend and its output is injected as authoritative facts \u2014 the LLM never performs arithmetic, it "
        "only chooses which tool to run. Any tool failure degrades silently to a normal grounded answer."
    ))
    story.append(H2("12.3 Structured output & resilience"))
    story.append(P(
        "The advisor returns JSON ({summary, opportunities, risks, recommendations, assumptions, confidence}). "
        "The parsing layer tolerates markdown fences and prose around the JSON, salvages JSON truncated "
        "mid-generation by bracket-depth repair, clamps confidence to [0,1], and fills missing keys. If the "
        "provider is down or returns unusable output after one retry, a safe fallback answer explains that AI "
        "is unavailable while the deterministic numbers remain available \u2014 the request never 500s."
    ))
    story.append(H2("12.4 Streaming (SSE)"))
    story.append(P(
        "POST /advisor/chat/stream returns a <b>text/event-stream</b> with three event kinds: "
        "<font face='DejaVu'>meta</font> (conversation id + cited RAG sources), repeated "
        "<font face='DejaVu'>delta</font> events (token-by-token text, rendered live), and a final "
        "<font face='DejaVu'>final</font> event carrying the persisted structured message \u2014 the same shape "
        "as the non-streaming endpoint \u2014 so the frontend can hydrate structured sections after the last "
        "token. If the provider cannot stream, the endpoint transparently falls back to the non-streaming "
        "structured path inside the stream. Conversations and messages are persisted on both paths."
    ))
    story.append(H2("12.5 Voice I/O"))
    story.append(P(
        "The frontend's <font face='DejaVu'>useVoice</font> hook uses the Web Speech API for speech-to-text and "
        "text-to-speech (Hindi supported by the browser), with graceful text fallback when the API is "
        "unsupported. The advisor answers in the language requested (English, Hindi or Hinglish) and keeps "
        "Indian digit grouping (\u20b91,50,000) in generated text."
    ))

    # ============================================================ 13
    story.append(H1("13. Frontend Application"))
    story.append(H2("13.1 Routing & code splitting"))
    story.append(P(
        "Public routes: <font face='DejaVu'>/login</font>, <font face='DejaVu'>/signup</font>. All other pages "
        "are lazy-loaded (React.lazy + Suspense) behind <font face='DejaVu'>RequireAuth</font>; "
        "<font face='DejaVu'>/admin</font> additionally requires the ADMIN role. Code splitting keeps the login "
        "screen fast on low-bandwidth rural connections while heavy pages (charts, admin) load on demand."
    ))
    story.append(TABLE([
        ["Route", "Page", "Key content"],
        ["/", "Dashboard", "Health score ring, loan readiness, risk level, engine financials, AI summary"],
        ["/onboarding, /business", "Onboarding", "5-step wizard: location, stage, products, money, goals"],
        ["/financials", "Financials", "Input form, engine results, scenario charts, cash-flow forecast"],
        ["/market", "Market", "Opportunity score, SWOT, competitor management, local price entry"],
        ["/schemes", "Schemes", "Ranked potentially-applicable schemes with official sources"],
        ["/risks", "Risks", "8 risk categories, severity, mitigations, data-basis labels"],
        ["/action-plan", "ActionPlan", "Prioritised, measurable steps with timeframes"],
        ["/advisor", "Advisor", "Streaming chat, suggested prompts, voice I/O, cited sources"],
        ["/reports", "Reports", "Business-plan PDF generation + download"],
        ["/profile", "Profile", "User details, KYC/documentation flags"],
        ["/admin", "Admin", "Users, businesses, AI usage, system health (RBAC)"],
    ], widths=[3.6 * cm, 3.0 * cm, 10.8 * cm]))
    story.append(H2("13.2 Data access"))
    story.append(P(
        "A single axios instance targets <font face='DejaVu'>/api/v1</font> with a 90-second timeout. A request "
        "interceptor attaches the JWT from localStorage; a response interceptor clears expired tokens and "
        "redirects to /login on 401. A <font face='DejaVu'>friendlyError()</font> helper maps status codes to "
        "plain, non-technical messages (\u201cCannot reach the server. Check your connection.\u201d) so raw "
        "exceptions never reach the user. React Query caches server state; i18next drives en/hi/Hinglish strings "
        "with correct Indian digit grouping in the formatting utilities."
    ))

    # ============================================================ 14
    story.append(H1("14. Caching, Rate Limiting & Security"))
    story.append(H2("14.1 Response caching"))
    story.append(P(
        "Analysis endpoints (market, risks, health-score, action-plan, schemes) are wrapped in a "
        "<font face='DejaVu'>@cached_analysis(key, ttl)</font> decorator backed by Redis. The cache key is a "
        "fingerprint of the business's mutable state, so it auto-invalidates when the user edits their profile "
        "or financials. When Redis is unreachable or REDIS_ENABLED is unset, the decorator is a transparent "
        "no-op \u2014 the endpoint computes fresh results."
    ))
    story.append(H2("14.2 Rate limiting"))
    story.append(P(
        "slowapi limits apply to auth, advisor chat (both streaming and non-streaming) and report generation. "
        "In Docker the limiter storage is Redis (<font face='DejaVu'>RATELIMIT_STORAGE_URI</font>), with "
        "in-memory fallback if Redis blips."
    ))
    story.append(H2("14.3 Security posture"))
    for t in [
        "JWT with bcrypt password hashing; SECRET_KEY must be changed in production.",
        "CORS restricted to configured origins; API keys never leave the backend.",
        "Prompt-injection guard delimiters and read-only financial facts in the AI layer.",
        "Ownership guards on all business-scoped routes (tested).",
        "GZip middleware compresses responses over 500 bytes.",
    ]:
        story.append(B(t))

    # ============================================================ 15
    story.append(H1("15. Reports: Business-Plan PDF"))
    story.append(P(
        "POST /business/{id}/reports/business-plan (rate limited) generates a 13-section A4 business plan with "
        "ReportLab. Every number in the PDF comes from the deterministic engine and the user's own inputs \u2014 "
        "never the LLM. Sections cover executive summary, description, products, startup costs, monthly revenue "
        "and costs, break-even analysis, ROI & payback, 12-month cash-flow summary, funding requirement, key "
        "risks with mitigations, potentially-applicable schemes (with the standard disclaimer), a time-boxed "
        "action plan, and a closing disclaimer that the plan is advisory only. The file is streamed as an "
        "attachment and a copy is persisted to the <font face='DejaVu'>generated_reports</font> volume, served "
        "back at <font face='DejaVu'>/reports</font>."
    ))

    # ============================================================ 16
    story.append(H1("16. Deployment"))
    story.append(H2("16.1 Docker Compose topology"))
    story.append(CODE(
        "services:\n"
        "  db:        pgvector/pgvector:pg16    # Postgres 16 + pgvector extension, volume pgdata\n"
        "  redis:     redis:7-alpine            # rate-limit storage + response cache\n"
        "  backend:   Dockerfile.backend        # uvicorn app.main:app on :8000, volume reports\n"
        "  frontend:  frontend/Dockerfile       # nginx serving SPA + proxying /api/v1, on :8080"
    ))
    story.append(H2("16.2 Environment configuration"))
    story.append(TABLE([
        ["Variable", "Purpose"],
        ["SECRET_KEY", "JWT signing \u2014 change in production"],
        ["DATABASE_URL", "SQLAlchemy URL (Postgres recommended, SQLite dev)"],
        ["REDIS_URL / REDIS_ENABLED", "Redis connection and cache switch"],
        ["RATELIMIT_STORAGE_URI", "Redis-backed rate-limit storage"],
        ["CORS_ORIGINS", "Comma-separated allowed origins"],
        ["LLM_PROVIDER / CHAT_MODEL / EMBEDDING_MODEL", "AI provider selection and models"],
        ["*_API_KEY, OLLAMA_HOST", "Provider credentials (backend only)"],
    ], widths=[6.2 * cm, 11.2 * cm]))
    story.append(P(
        "Startup runs Alembic migrations and an idempotent seed (demo entrepreneur with a complete food-processing "
        "business, verified government schemes, and a knowledge base). Production notes: strong SECRET_KEY, real "
        "CORS origins, HTTPS termination in front of nginx, and for very large corpora a dedicated "
        "<font face='DejaVu'>embedding vector(1536)</font> column with an ivfflat/HNSW index."
    ))

    # ============================================================ 17
    story.append(H1("17. Testing & Quality"))
    story.append(P(
        "The backend ships <b>91 tests</b> (<font face='DejaVu'>pytest</font>, unit + API integration) in "
        "<font face='DejaVu'>backend/tests/</font>:"
    ))
    for t in [
        "<b>Financial engine:</b> break-even, ROI, payback, cash flow, scenarios, NaN/zero/huge-input edge cases.",
        "<b>Engines:</b> scoring, risk and scheme matching rules.",
        "<b>RAG:</b> chunking, embedding fallback, retrieval over seeded knowledge.",
        "<b>AI resilience:</b> invalid JSON, provider failure, timeout \u2192 safe fallback; truncated-JSON salvage.",
        "<b>API integration:</b> auth, RBAC, ownership guards, onboarding, financials, analysis endpoints.",
        "<b>Frontend:</b> TypeScript strict build (tsc -b) + Vite production build as the CI gate.",
    ]:
        story.append(B(t))
    story.append(NOTE(
        "Run backend tests with: <font face='DejaVu'>cd backend &amp;&amp; python -m pytest tests/ -q</font>. "
        "Run the frontend build with: <font face='DejaVu'>cd frontend &amp;&amp; npm run build</font>."
    ))

    # ============================================================ 18
    story.append(H1("18. End-to-End Application Workflow"))
    story.append(IMG("app_workflow.png", 16.2))
    story.append(CAP("Figure 4 \u2014 User journey: signup \u2192 onboarding \u2192 financials \u2192 dashboard "
                     "\u2192 market/risk/schemes/action-plan \u2192 AI advisor and business-plan PDF."))
    story.append(IMG("working_flowchart.png", 12.0))
    story.append(CAP("Figure 5 \u2014 Working flowchart (A4-sized, 2480 \u00d7 3508 px at 300 dpi) ready to attach "
                     "in the SIH submission PDF."))
    story.append(P(
        "A first-time user registers, completes the 5-step onboarding wizard, and enters twelve financial inputs. "
        "The deterministic engine immediately produces revenue, costs, profit, break-even, ROI, payback, working "
        "capital and funding gap. The dashboard combines these with the Health Score, Loan Readiness, risk level "
        "and market score. Four parallel analyses (market, risks, schemes, action plan) are each computed from "
        "engine facts and user data. The AI advisor then answers questions grounded in RAG knowledge and those "
        "same deterministic facts, and the Reports page turns everything into a bank-ready business-plan PDF. "
        "Every screen is available in English, Hindi and Hinglish, with voice I/O on the advisor."
    ))

    # ============================================================ 19
    story.append(H1("19. Conclusion"))
    story.append(P(
        "Gramin Udyam Mitra demonstrates a production-grade pattern for trustworthy AI in a high-stakes domain: "
        "deterministic engines own every number, the LLM is confined to grounded advice with structured output "
        "and safe fallbacks, data provenance is labelled on every figure, and the whole system degrades "
        "gracefully when any external service is unavailable. The result is an assistant rural entrepreneurs can "
        "actually rely on \u2014 one that never guesses a profit, invents a scheme, or promises a loan."
    ))
    story.append(Spacer(1, 8))
    story.append(P(
        "<i>Generated from the project source code on 10 September 2026. All diagrams are produced from the "
        "architecture described in this document; regenerate with "
        "<font face='DejaVu'>python docs/render_diagrams.py</font> (requires Chrome) and "
        "<font face='DejaVu'>python docs/generate_pdf.py</font>.</i>", S_CAPTION
    ))

    doc.multiBuild(story)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    build()