"""Risk Scoring Agent: LLM + rule-based risk assessment."""
from __future__ import annotations
import json, re, time
from typing import Any, Dict, List
from core.config import settings
from core.models import AgentState, FinancialMetrics, ProcessingStatus, RiskFactor, RiskLevel, RiskScoreResult

_SYSTEM = """You are a quantitative risk analyst. Analyse the financial document and
return ONLY a JSON object with:
{"risk_factors":[{"category":"market|credit|liquidity|operational|regulatory",
"description":"...","severity":"low|medium|high|critical","score":0.0-1.0,
"evidence":"...","mitigation":"..."}],
"market_risk_score":0.0,"credit_risk_score":0.0,"liquidity_risk_score":0.0,
"operational_risk_score":0.0,"regulatory_risk_score":0.0,
"scoring_rationale":"...","confidence":0.0}"""

def _rule_risks(m: FinancialMetrics) -> List[RiskFactor]:
    risks = []
    if m.current_ratio is not None:
        if m.current_ratio < 1.0:
            risks.append(RiskFactor(category="liquidity",
                description="Current ratio below 1.0 — potential liquidity crisis",
                severity=RiskLevel.HIGH, score=0.80,
                evidence=f"Current ratio: {m.current_ratio:.2f}",
                mitigation="Improve working capital; seek credit facilities."))
        elif m.current_ratio < 1.5:
            risks.append(RiskFactor(category="liquidity",
                description="Current ratio 1.0–1.5 — tight liquidity",
                severity=RiskLevel.MEDIUM, score=0.50,
                evidence=f"Current ratio: {m.current_ratio:.2f}",
                mitigation="Monitor cash conversion cycle."))
    if m.debt_to_equity is not None:
        if m.debt_to_equity > 3.0:
            risks.append(RiskFactor(category="credit",
                description="High leverage — D/E exceeds 3x",
                severity=RiskLevel.HIGH, score=0.75,
                evidence=f"D/E ratio: {m.debt_to_equity:.2f}",
                mitigation="Develop debt reduction plan."))
        elif m.debt_to_equity > 2.0:
            risks.append(RiskFactor(category="credit",
                description="Elevated leverage — D/E above 2x",
                severity=RiskLevel.MEDIUM, score=0.55,
                evidence=f"D/E ratio: {m.debt_to_equity:.2f}",
                mitigation="Limit new borrowing."))
    if m.profit_margin is not None and m.profit_margin < 0:
        risks.append(RiskFactor(category="operational",
            description="Negative profit margin — operating at a loss",
            severity=RiskLevel.HIGH, score=0.78,
            evidence=f"Profit margin: {m.profit_margin*100:.1f}%",
            mitigation="Implement cost-reduction programme."))
    if m.free_cash_flow is not None and m.free_cash_flow < 0:
        risks.append(RiskFactor(category="liquidity",
            description="Negative free cash flow — cash burn",
            severity=RiskLevel.MEDIUM, score=0.60,
            evidence=f"FCF: ${m.free_cash_flow:.1f}M",
            mitigation="Review capex priorities."))
    return risks

def _cat_score(factors: List[RiskFactor], cat: str) -> float:
    s = [f.score for f in factors if f.category == cat]
    return round(0.6*max(s)+0.4*sum(s)/len(s), 4) if s else 0.0

def _composite(cats: List[float]) -> float:
    return round(sum(s*w for s,w in zip(cats,[0.25,0.20,0.25,0.15,0.15])), 4)

def _to_level(score: float) -> RiskLevel:
    if score >= 0.90: return RiskLevel.CRITICAL
    if score >= settings.RISK_HIGH_THRESHOLD: return RiskLevel.HIGH
    if score >= settings.RISK_MEDIUM_THRESHOLD: return RiskLevel.MEDIUM
    return RiskLevel.LOW

class RiskScoringAgent:
    def __init__(self):
        try:
            from langchain_openai import ChatOpenAI
            self.llm = ChatOpenAI(model=settings.OPENAI_MODEL, temperature=0.05,
                max_tokens=2048, openai_api_key=settings.OPENAI_API_KEY)
        except Exception:
            self.llm = None

    def __call__(self, state: AgentState) -> AgentState:
        doc = state.document
        doc.status = ProcessingStatus.SCORING
        kw = {"risk","uncertainty","volatility","default","regulatory","compliance","litigation"}
        scored = sorted(doc.chunks, key=lambda c: sum(1 for k in kw if k in c.content.lower()), reverse=True)
        risk_text = "\n\n".join(c.content for c in scored[:15])
        metrics = doc.metrics or FinancialMetrics()
        try:
            llm_r = self._llm_score(risk_text, metrics)
            llm_factors = [RiskFactor(**f) for f in llm_r.get("risk_factors",[])]
        except Exception:
            llm_r, llm_factors = {}, []
        rule_factors = _rule_risks(metrics)
        # Merge
        all_f = list(llm_factors)
        existing_cats = {f.category for f in llm_factors}
        for rf in rule_factors:
            if rf.category not in existing_cats:
                all_f.append(rf)
        all_f = all_f[:10]
        ms = llm_r.get("market_risk_score") or _cat_score(all_f,"market")
        cs = llm_r.get("credit_risk_score") or _cat_score(all_f,"credit")
        ls = llm_r.get("liquidity_risk_score") or _cat_score(all_f,"liquidity")
        os_ = llm_r.get("operational_risk_score") or _cat_score(all_f,"operational")
        rs = llm_r.get("regulatory_risk_score") or _cat_score(all_f,"regulatory")
        overall = _composite([ms,cs,ls,os_,rs])
        doc.risk_score = RiskScoreResult(
            overall_score=overall, risk_level=_to_level(overall),
            risk_factors=all_f,
            market_risk_score=ms, credit_risk_score=cs,
            liquidity_risk_score=ls, operational_risk_score=os_,
            regulatory_risk_score=rs,
            scoring_rationale=llm_r.get("scoring_rationale",""),
            confidence=llm_r.get("confidence",0.7))
        state.completed_steps.append("risk_scoring")
        state.messages.append({"role":"risk_scoring_agent",
            "content":f"Risk: {overall:.2f} ({_to_level(overall).value}), {len(all_f)} factors."})
        state.document = doc
        return state

    def _llm_score(self, text: str, metrics: FinancialMetrics) -> Dict[str, Any]:
        if not self.llm: raise RuntimeError("LLM not available")
        from langchain_core.messages import HumanMessage, SystemMessage
        mj = metrics.model_dump_json(exclude={"raw_extracted"})
        resp = self.llm.invoke([SystemMessage(content=_SYSTEM),
            HumanMessage(content=f"Document:\n{text[:8000]}\n\nMetrics:\n{mj}")])
        raw = re.sub(r"```(?:json)?","",resp.content).strip("` \n")
        return json.loads(raw)
