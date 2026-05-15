"""LangGraph orchestrator — wires all agents into a DAG."""
from __future__ import annotations
import time
from typing import Callable, Literal
from langgraph.graph import END, START, StateGraph
from agents.ingestion_agent import IngestionAgent
from agents.extraction_agent import ExtractionAgent
from agents.risk_scoring_agent import RiskScoringAgent
from agents.report_generation_agent import ReportGenerationAgent
from core.models import AgentState, FinancialDocument, ProcessingStatus

def _wrap(agent, name: str) -> Callable[[dict], dict]:
    def node(s: dict) -> dict:
        state = AgentState(**s)
        return agent(state).model_dump()
    node.__name__ = name
    return node

def _after_ingestion(s: dict):
    return "extraction" if AgentState(**s).document.status != ProcessingStatus.FAILED else "end"

def _after_extraction(s: dict):
    return "risk_scoring" if AgentState(**s).document.status != ProcessingStatus.FAILED else "end"

def _after_risk(s: dict):
    return "report_generation" if AgentState(**s).document.status != ProcessingStatus.FAILED else "end"

def build_pipeline():
    g = StateGraph(dict)
    g.add_node("ingestion", _wrap(IngestionAgent(), "ingestion"))
    g.add_node("extraction", _wrap(ExtractionAgent(), "extraction"))
    g.add_node("risk_scoring", _wrap(RiskScoringAgent(), "risk_scoring"))
    g.add_node("report_generation", _wrap(ReportGenerationAgent(), "report_generation"))
    g.add_edge(START, "ingestion")
    g.add_conditional_edges("ingestion", _after_ingestion, {"extraction":"extraction","end":END})
    g.add_conditional_edges("extraction", _after_extraction, {"risk_scoring":"risk_scoring","end":END})
    g.add_conditional_edges("risk_scoring", _after_risk, {"report_generation":"report_generation","end":END})
    g.add_edge("report_generation", END)
    return g.compile()

class FinancialPipeline:
    def __init__(self):
        self._graph = build_pipeline()

    def run(self, document: FinancialDocument) -> FinancialDocument:
        t0 = time.perf_counter()
        try:
            final = AgentState(**self._graph.invoke(AgentState(document=document).model_dump()))
        except Exception as exc:
            document.status = ProcessingStatus.FAILED
            document.error_message = str(exc)
            return document
        result = final.document
        result.processing_time_ms = (time.perf_counter()-t0)*1000
        return result

_pipeline = None

def get_pipeline() -> FinancialPipeline:
    global _pipeline
    if _pipeline is None:
        _pipeline = FinancialPipeline()
    return _pipeline
