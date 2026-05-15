"""Extraction Agent: GPT-4o financial metric extraction."""
from __future__ import annotations
import json, re, time
from typing import Any, Dict, Optional
from core.config import settings
from core.models import AgentState, FinancialMetrics, ProcessingStatus

_SYSTEM = """You are a financial analyst. Extract metrics from the document and
return ONLY a valid JSON object with these keys (null if not found):
revenue, net_income, gross_profit, operating_income, ebitda, total_assets,
total_liabilities, shareholders_equity, cash_and_equivalents, operating_cash_flow,
free_cash_flow, eps, pe_ratio, currency, fiscal_year, fiscal_quarter,
company_name, ticker_symbol.
Monetary values in millions. Ratios/percentages as decimals."""

def normalise_financial_value(v: str) -> Optional[float]:
    v = v.replace(",", "").strip()
    patterns = [
        (r"\$?([\d.]+)\s*(?:billion|bn)", 1000),
        (r"\$?([\d.]+)\s*(?:million|mn|m)(?!\w)", 1),
        (r"\$?([\d.]+)\s*(?:thousand|k)(?!\w)", 0.001),
    ]
    for pat, scale in patterns:
        m = re.match(pat, v, re.IGNORECASE)
        if m:
            return float(m.group(1)) * scale
    try: return float(v)
    except: return None

def compute_derived_ratios(m: FinancialMetrics) -> FinancialMetrics:
    if m.revenue and m.net_income and m.revenue != 0:
        m.profit_margin = round(m.net_income / m.revenue, 4)
    if m.total_liabilities and m.shareholders_equity and m.shareholders_equity != 0:
        m.debt_to_equity = round(m.total_liabilities / m.shareholders_equity, 4)
    if m.net_income and m.shareholders_equity and m.shareholders_equity != 0:
        m.return_on_equity = round(m.net_income / m.shareholders_equity, 4)
    if m.net_income and m.total_assets and m.total_assets != 0:
        m.return_on_assets = round(m.net_income / m.total_assets, 4)
    if m.free_cash_flow is None and m.operating_cash_flow:
        m.free_cash_flow = round(m.operating_cash_flow * 0.90, 2)
    return m

_HEURISTIC_PATTERNS = {
    "revenue": [r"(?:total\s+)?revenue[s]?\s*[:\$]?\s*([\d,]+(?:\.\d+)?)\s*(?:million|billion)?"],
    "net_income": [r"net\s+(?:income|earnings|profit)\s*[:\$]?\s*([\d,]+(?:\.\d+)?)"],
    "total_assets": [r"total\s+assets\s*[:\$]?\s*([\d,]+(?:\.\d+)?)"],
    "ebitda": [r"ebitda\s*[:\$]?\s*([\d,]+(?:\.\d+)?)"],
}

def _heuristic_extract(text: str) -> Dict[str, Any]:
    result: Dict[str, Any] = {k: None for k in [
        "revenue","net_income","gross_profit","operating_income","ebitda",
        "total_assets","total_liabilities","shareholders_equity",
        "cash_and_equivalents","operating_cash_flow","free_cash_flow",
        "eps","pe_ratio","currency","fiscal_year","fiscal_quarter",
        "company_name","ticker_symbol","raw_extracted"]}
    result["currency"] = "USD"; result["raw_extracted"] = {}
    tl = text.lower()
    for field, pats in _HEURISTIC_PATTERNS.items():
        for pat in pats:
            m = re.search(pat, tl)
            if m:
                try: result[field] = float(m.group(1).replace(",",""))
                except: pass
                break
    ym = re.search(r"fiscal\s+year\s+(\d{4})|fy\s*(\d{4})", tl)
    if ym:
        result["fiscal_year"] = int(ym.group(1) or ym.group(2))
    return result

def _to_metrics(d: Dict[str, Any]) -> FinancialMetrics:
    float_fields = ["revenue","net_income","gross_profit","operating_income","ebitda",
        "total_assets","total_liabilities","shareholders_equity","cash_and_equivalents",
        "operating_cash_flow","free_cash_flow","eps","pe_ratio"]
    cleaned = {k: (float(d[k]) if d.get(k) is not None else None) for k in float_fields}
    cleaned["currency"] = d.get("currency","USD") or "USD"
    cleaned["fiscal_year"] = int(d["fiscal_year"]) if d.get("fiscal_year") else None
    cleaned["fiscal_quarter"] = int(d["fiscal_quarter"]) if d.get("fiscal_quarter") else None
    cleaned["raw_extracted"] = d.get("raw_extracted", {})
    return FinancialMetrics(**cleaned)

class ExtractionAgent:
    def __init__(self):
        try:
            from langchain_openai import ChatOpenAI
            self.llm = ChatOpenAI(model=settings.OPENAI_MODEL,
                temperature=settings.OPENAI_TEMPERATURE,
                max_tokens=settings.OPENAI_MAX_TOKENS,
                openai_api_key=settings.OPENAI_API_KEY)
        except Exception:
            self.llm = None

    def __call__(self, state: AgentState) -> AgentState:
        doc = state.document
        doc.status = ProcessingStatus.EXTRACTING
        kw = {"revenue","income","profit","assets","liabilities","equity",
              "cash","ebitda","earnings","balance sheet","cash flow"}
        scored = sorted(doc.chunks[:60],
            key=lambda c: sum(1 for k in kw if k in c.content.lower()), reverse=True)
        context = "\n\n".join(c.content for c in scored[:20])[:12000]
        try:
            raw = self._llm_extract(context, doc.metadata.document_type.value)
        except Exception:
            raw = _heuristic_extract(context)
        metrics = compute_derived_ratios(_to_metrics(raw))
        doc.metrics = metrics
        if not doc.metadata.company_name and raw.get("company_name"):
            doc.metadata.company_name = raw["company_name"]
        if not doc.metadata.ticker_symbol and raw.get("ticker_symbol"):
            doc.metadata.ticker_symbol = raw["ticker_symbol"]
        state.completed_steps.append("extraction")
        state.messages.append({"role":"extraction_agent",
            "content": f"Extracted metrics. Revenue: {metrics.revenue}, Net Income: {metrics.net_income}"})
        state.document = doc
        return state

    def _llm_extract(self, text: str, doc_type: str) -> Dict[str, Any]:
        if not self.llm: raise RuntimeError("LLM not available")
        from langchain_core.messages import HumanMessage, SystemMessage
        resp = self.llm.invoke([SystemMessage(content=_SYSTEM),
            HumanMessage(content=f"Document type: {doc_type}\n\n{text}")])
        raw = re.sub(r"```(?:json)?", "", resp.content).strip("` \n")
        return json.loads(raw)
