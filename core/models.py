"""All Pydantic data models."""
from __future__ import annotations
import uuid
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class DocumentType(str, Enum):
    ANNUAL_REPORT = "annual_report"
    QUARTERLY_REPORT = "quarterly_report"
    EARNINGS_CALL = "earnings_call"
    SEC_FILING = "sec_filing"
    BALANCE_SHEET = "balance_sheet"
    INCOME_STATEMENT = "income_statement"
    CASH_FLOW = "cash_flow"
    RISK_DISCLOSURE = "risk_disclosure"
    PROSPECTUS = "prospectus"
    AUDIT_REPORT = "audit_report"
    UNKNOWN = "unknown"

class RiskLevel(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"

class ProcessingStatus(str, Enum):
    PENDING = "pending"
    INGESTING = "ingesting"
    EXTRACTING = "extracting"
    SCORING = "scoring"
    GENERATING_REPORT = "generating_report"
    COMPLETED = "completed"
    FAILED = "failed"

class AgentType(str, Enum):
    INGESTION = "ingestion"
    EXTRACTION = "extraction"
    RISK_SCORING = "risk_scoring"
    REPORT_GENERATION = "report_generation"
    ORCHESTRATOR = "orchestrator"

class FinancialMetrics(BaseModel):
    revenue: Optional[float] = None
    net_income: Optional[float] = None
    gross_profit: Optional[float] = None
    operating_income: Optional[float] = None
    ebitda: Optional[float] = None
    total_assets: Optional[float] = None
    total_liabilities: Optional[float] = None
    shareholders_equity: Optional[float] = None
    cash_and_equivalents: Optional[float] = None
    operating_cash_flow: Optional[float] = None
    free_cash_flow: Optional[float] = None
    debt_to_equity: Optional[float] = None
    current_ratio: Optional[float] = None
    quick_ratio: Optional[float] = None
    return_on_equity: Optional[float] = None
    return_on_assets: Optional[float] = None
    profit_margin: Optional[float] = None
    revenue_growth_yoy: Optional[float] = None
    eps: Optional[float] = None
    pe_ratio: Optional[float] = None
    currency: str = "USD"
    fiscal_year: Optional[int] = None
    fiscal_quarter: Optional[int] = None
    raw_extracted: Dict[str, Any] = Field(default_factory=dict)

class RiskFactor(BaseModel):
    factor_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    category: str
    description: str
    severity: RiskLevel
    score: float = Field(..., ge=0.0, le=1.0)
    evidence: str
    mitigation: Optional[str] = None

class RiskScoreResult(BaseModel):
    overall_score: float = Field(..., ge=0.0, le=1.0)
    risk_level: RiskLevel
    risk_factors: List[RiskFactor] = Field(default_factory=list)
    market_risk_score: float = 0.0
    credit_risk_score: float = 0.0
    liquidity_risk_score: float = 0.0
    operational_risk_score: float = 0.0
    regulatory_risk_score: float = 0.0
    scoring_rationale: str = ""
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    scored_at: datetime = Field(default_factory=datetime.utcnow)

class DocumentChunk(BaseModel):
    chunk_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    document_id: str
    content: str
    chunk_index: int
    page_number: Optional[int] = None
    section: Optional[str] = None
    embedding: Optional[List[float]] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)

class DocumentMetadata(BaseModel):
    filename: str
    file_type: str
    file_size_bytes: int
    page_count: Optional[int] = None
    word_count: Optional[int] = None
    language: str = "en"
    company_name: Optional[str] = None
    ticker_symbol: Optional[str] = None
    document_type: DocumentType = DocumentType.UNKNOWN
    document_date: Optional[datetime] = None
    source: Optional[str] = None
    checksum: Optional[str] = None

class FinancialDocument(BaseModel):
    document_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    metadata: DocumentMetadata
    status: ProcessingStatus = ProcessingStatus.PENDING
    chunks: List[DocumentChunk] = Field(default_factory=list)
    metrics: Optional[FinancialMetrics] = None
    risk_score: Optional[RiskScoreResult] = None
    report_path: Optional[str] = None
    error_message: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    processing_time_ms: Optional[float] = None

class AgentState(BaseModel):
    document: FinancialDocument
    messages: List[Dict[str, str]] = Field(default_factory=list)
    current_agent: AgentType = AgentType.ORCHESTRATOR
    errors: List[str] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)
    completed_steps: List[str] = Field(default_factory=list)

class UploadDocumentResponse(BaseModel):
    document_id: str
    filename: str
    status: ProcessingStatus
    message: str
    estimated_processing_time_seconds: int = 30

class DocumentStatusResponse(BaseModel):
    document_id: str
    status: ProcessingStatus
    progress_percent: float
    current_step: str
    created_at: datetime
    updated_at: datetime
    error_message: Optional[str] = None

class SearchQuery(BaseModel):
    query: str = Field(..., min_length=3, max_length=1000)
    top_k: int = Field(default=5, ge=1, le=20)
    document_ids: Optional[List[str]] = None
    filters: Optional[Dict[str, Any]] = None
    similarity_threshold: float = Field(default=0.75, ge=0.0, le=1.0)

class SearchResult(BaseModel):
    chunk_id: str
    document_id: str
    content: str
    similarity_score: float
    metadata: Dict[str, Any]
    highlights: List[str] = Field(default_factory=list)

class SearchResponse(BaseModel):
    query: str
    results: List[SearchResult]
    total_found: int
    search_time_ms: float

class HealthResponse(BaseModel):
    status: str
    version: str
    uptime_seconds: float
    services: Dict[str, str]
    timestamp: datetime = Field(default_factory=datetime.utcnow)

class Token(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int

class UserCreate(BaseModel):
    email: str
    password: str = Field(..., min_length=8)
    full_name: str

class UserResponse(BaseModel):
    user_id: str
    email: str
    full_name: str
    is_active: bool
    created_at: datetime
