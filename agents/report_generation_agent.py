"""Report Generation Agent: HTML + JSON report rendering."""
from __future__ import annotations
import json, time
from datetime import datetime
from pathlib import Path
from jinja2 import Environment, BaseLoader
from core.config import settings
from core.models import AgentState, FinancialDocument, ProcessingStatus

_TPL = """<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8"/>
<title>Financial Report — {{ doc.metadata.company_name or doc.metadata.filename }}</title>
<style>
*{box-sizing:border-box;margin:0;padding:0}
body{font-family:Segoe UI,Arial,sans-serif;font-size:13px;color:#1a1a2e;background:#f7f8fc;padding:32px}
.wrap{max-width:960px;margin:0 auto;background:#fff;border-radius:8px;box-shadow:0 2px 12px rgba(0,0,0,.08);overflow:hidden}
.hdr{background:linear-gradient(135deg,#0f3460,#16213e);color:#fff;padding:36px 40px}
.hdr h1{font-size:22px;font-weight:700}.hdr .sub{font-size:13px;opacity:.75;margin-top:6px}
.badge{display:inline-block;padding:3px 10px;border-radius:99px;font-size:11px;font-weight:600;text-transform:uppercase}
.bl{background:#d1fae5;color:#065f46}.bm{background:#fef3c7;color:#92400e}
.bh{background:#fee2e2;color:#991b1b}.bc{background:#7f1d1d;color:#fef2f2}
.sec{padding:32px 40px;border-bottom:1px solid #e5e7eb}
.sec h2{font-size:16px;font-weight:700;color:#0f3460;margin-bottom:16px;padding-bottom:8px;border-bottom:2px solid #e0e7ff}
.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:16px}
.card{background:#f0f4ff;border-radius:6px;padding:16px}
.clabel{font-size:11px;color:#6b7280;text-transform:uppercase;letter-spacing:.05em}
.cval{font-size:20px;font-weight:700;color:#0f3460;margin-top:4px}
.risk-row{display:flex;align-items:center;gap:32px}
.circle{width:100px;height:100px;border-radius:50%;display:flex;align-items:center;justify-content:center;font-size:26px;font-weight:800;color:#fff;flex-shrink:0}
table{width:100%;border-collapse:collapse;margin-top:12px}
th{background:#f3f4f6;text-align:left;padding:10px 12px;font-size:11px;text-transform:uppercase;letter-spacing:.04em;color:#374151}
td{padding:10px 12px;border-top:1px solid #f3f4f6;vertical-align:top}
.narr{line-height:1.7;color:#374151;white-space:pre-wrap}
.foot{padding:20px 40px;font-size:11px;color:#9ca3af;text-align:center}
</style></head><body>
<div class="wrap">
<div class="hdr">
  <h1>Financial Intelligence Report</h1>
  <div class="sub">{{ doc.metadata.company_name or doc.metadata.filename }}{% if doc.metadata.ticker_symbol %} · {{ doc.metadata.ticker_symbol }}{% endif %} · {{ ts }}</div>
  <div style="margin-top:14px">
    <span class="badge b{{ rl[0] }}">Risk: {{ rl|upper }}</span>
    &nbsp;<span class="badge" style="background:#e0e7ff;color:#3730a3">{{ doc.metadata.document_type.value.replace("_"," ")|title }}</span>
  </div>
</div>
<div class="sec"><h2>Executive Summary</h2><p class="narr">{{ narr }}</p></div>
{% if m %}
<div class="sec"><h2>Financial Metrics</h2><div class="grid">
{% for lbl,val,fmt in metrics_rows %}{% if val is not none %}
<div class="card"><div class="clabel">{{ lbl }}</div><div class="cval">{{ fmt }}</div></div>
{% endif %}{% endfor %}
</div></div>{% endif %}
{% if r %}
<div class="sec"><h2>Risk Assessment</h2>
<div class="risk-row">
  <div class="circle" style="background:{{ rc }}">{{ (r.overall_score*100)|int }}%</div>
  <div>
    <p class="narr">{{ r.scoring_rationale }}</p>
    <div style="display:grid;grid-template-columns:repeat(5,1fr);gap:10px;margin-top:16px">
    {% for cat,score in cat_scores %}
    <div style="text-align:center">
      <div style="font-size:11px;color:#6b7280;text-transform:uppercase">{{ cat }}</div>
      <div style="font-size:18px;font-weight:700;color:{{ '#991b1b' if score>0.7 else '#92400e' if score>0.45 else '#065f46' }}">{{ (score*100)|int }}%</div>
    </div>{% endfor %}
    </div>
  </div>
</div></div>
{% if r.risk_factors %}
<div class="sec"><h2>Risk Factors</h2>
<table><thead><tr><th>Category</th><th>Description</th><th>Severity</th><th>Score</th><th>Mitigation</th></tr></thead>
<tbody>{% for f in r.risk_factors %}
<tr><td style="font-weight:600;text-transform:capitalize">{{ f.category }}</td>
<td>{{ f.description }}</td>
<td><span class="badge b{{ f.severity.value[0] }}">{{ f.severity.value }}</span></td>
<td>{{ (f.score*100)|int }}%</td>
<td style="color:#6b7280;font-size:12px">{{ f.mitigation or "—" }}</td></tr>
{% endfor %}</tbody></table></div>{% endif %}{% endif %}
<div class="sec"><h2>Document Info</h2>
<table><tbody>
<tr><td><b>File</b></td><td>{{ doc.metadata.filename }}</td></tr>
<tr><td><b>Type</b></td><td>{{ doc.metadata.file_type.upper() }}</td></tr>
<tr><td><b>Pages</b></td><td>{{ doc.metadata.page_count or "N/A" }}</td></tr>
<tr><td><b>Words</b></td><td>{{ "{:,}".format(doc.metadata.word_count) if doc.metadata.word_count else "N/A" }}</td></tr>
<tr><td><b>Chunks</b></td><td>{{ doc.chunks|length }}</td></tr>
<tr><td><b>Document ID</b></td><td>{{ doc.document_id }}</td></tr>
</tbody></table></div>
<div class="foot">Generated by Multi-Agent Financial Intelligence System · {{ ts }}</div>
</div></body></html>"""

class ReportGenerationAgent:
    def __init__(self):
        self.jinja = Environment(loader=BaseLoader())
        try:
            from langchain_openai import ChatOpenAI
            self.llm = ChatOpenAI(model=settings.OPENAI_MODEL, temperature=0.3,
                max_tokens=600, openai_api_key=settings.OPENAI_API_KEY)
        except Exception:
            self.llm = None

    def __call__(self, state: AgentState) -> AgentState:
        doc = state.document
        doc.status = ProcessingStatus.GENERATING_REPORT
        narr = self._narrative(doc)
        path = self._html(doc, narr)
        self._json(doc)
        doc.report_path = str(path)
        doc.status = ProcessingStatus.COMPLETED
        state.completed_steps.append("report_generation")
        state.messages.append({"role":"report_generation_agent","content":f"Report at {path}"})
        state.document = doc
        return state

    def _narrative(self, doc: FinancialDocument) -> str:
        try:
            if not self.llm: raise RuntimeError()
            from langchain_core.messages import HumanMessage, SystemMessage
            m, r = doc.metrics, doc.risk_score
            ms = f"Revenue: {m.revenue}M, Net Income: {m.net_income}M" if m else "N/A"
            rs = f"Risk: {r.risk_level.value} ({r.overall_score:.0%})" if r else "N/A"
            resp = self.llm.invoke([
                SystemMessage(content="Write a 3-5 sentence executive summary for a financial report. Be precise and objective. No markdown."),
                HumanMessage(content=f"File: {doc.metadata.filename}\nCompany: {doc.metadata.company_name}\nMetrics: {ms}\nRisk: {rs}")])
            return resp.content.strip()
        except Exception:
            return (f"This report covers '{doc.metadata.filename}', a "
                    f"{doc.metadata.document_type.value.replace('_',' ')} document. "
                    "Automated extraction and risk scoring have been applied.")

    def _html(self, doc: FinancialDocument, narr: str):
        r = doc.risk_score
        m = doc.metrics
        rl = r.risk_level.value if r else "low"
        rc = {"low":"#059669","medium":"#d97706","high":"#dc2626","critical":"#7f1d1d"}.get(rl,"#374151")
        metrics_rows = []
        if m:
            for lbl, val, fmt in [
                ("Revenue", m.revenue, f"{m.currency} {m.revenue:,.1f}M" if m.revenue else None),
                ("Net Income", m.net_income, f"{m.currency} {m.net_income:,.1f}M" if m.net_income else None),
                ("EBITDA", m.ebitda, f"{m.currency} {m.ebitda:,.1f}M" if m.ebitda else None),
                ("Total Assets", m.total_assets, f"{m.currency} {m.total_assets:,.1f}M" if m.total_assets else None),
                ("Total Liabilities", m.total_liabilities, f"{m.currency} {m.total_liabilities:,.1f}M" if m.total_liabilities else None),
                ("Operating CF", m.operating_cash_flow, f"{m.currency} {m.operating_cash_flow:,.1f}M" if m.operating_cash_flow else None),
                ("Profit Margin", m.profit_margin, f"{m.profit_margin*100:.1f}%" if m.profit_margin is not None else None),
                ("ROE", m.return_on_equity, f"{m.return_on_equity*100:.1f}%" if m.return_on_equity is not None else None),
                ("D/E Ratio", m.debt_to_equity, f"{m.debt_to_equity:.2f}x" if m.debt_to_equity is not None else None),
            ]:
                metrics_rows.append((lbl, val, fmt))
        cat_scores = []
        if r:
            cat_scores = [("Market", r.market_risk_score),("Credit", r.credit_risk_score),
                ("Liquidity", r.liquidity_risk_score),("Ops", r.operational_risk_score),
                ("Regulatory", r.regulatory_risk_score)]
        tpl = self.jinja.from_string(_TPL)
        html = tpl.render(doc=doc, m=m, r=r, narr=narr, rl=rl, rc=rc,
                          metrics_rows=metrics_rows, cat_scores=cat_scores,
                          ts=datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC"))
        d = Path(settings.REPORTS_DIR); d.mkdir(parents=True, exist_ok=True)
        p = d / f"{doc.document_id}_report.html"
        p.write_text(html, encoding="utf-8")
        return p

    def _json(self, doc: FinancialDocument):
        d = Path(settings.REPORTS_DIR); d.mkdir(parents=True, exist_ok=True)
        p = d / f"{doc.document_id}_summary.json"
        summary = {"document_id":doc.document_id,"filename":doc.metadata.filename,
            "company_name":doc.metadata.company_name,
            "document_type":doc.metadata.document_type.value,"status":doc.status.value,
            "metrics":doc.metrics.model_dump() if doc.metrics else None,
            "risk_score":doc.risk_score.model_dump() if doc.risk_score else None,
            "generated_at":datetime.utcnow().isoformat()}
        p.write_text(json.dumps(summary,indent=2,default=str))
