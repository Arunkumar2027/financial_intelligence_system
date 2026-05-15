CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE TABLE IF NOT EXISTS documents (
    document_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    filename TEXT NOT NULL, file_type TEXT NOT NULL,
    file_size_bytes BIGINT, page_count INT, word_count INT,
    language TEXT DEFAULT 'en', company_name TEXT, ticker_symbol TEXT,
    document_type TEXT DEFAULT 'unknown', status TEXT NOT NULL DEFAULT 'pending',
    error_message TEXT, report_path TEXT, processing_time_ms FLOAT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW());
CREATE TABLE IF NOT EXISTS financial_metrics (
    id SERIAL PRIMARY KEY,
    document_id UUID REFERENCES documents(document_id) ON DELETE CASCADE,
    revenue FLOAT, net_income FLOAT, gross_profit FLOAT, ebitda FLOAT,
    total_assets FLOAT, total_liabilities FLOAT, shareholders_equity FLOAT,
    profit_margin FLOAT, debt_to_equity FLOAT, return_on_equity FLOAT,
    currency TEXT DEFAULT 'USD', fiscal_year INT, fiscal_quarter INT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW());
CREATE TABLE IF NOT EXISTS risk_scores (
    id SERIAL PRIMARY KEY,
    document_id UUID REFERENCES documents(document_id) ON DELETE CASCADE,
    overall_score FLOAT NOT NULL, risk_level TEXT NOT NULL,
    market_risk_score FLOAT, credit_risk_score FLOAT,
    liquidity_risk_score FLOAT, operational_risk_score FLOAT,
    regulatory_risk_score FLOAT, scoring_rationale TEXT, confidence FLOAT,
    scored_at TIMESTAMPTZ NOT NULL DEFAULT NOW());
CREATE TABLE IF NOT EXISTS users (
    user_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    email TEXT UNIQUE NOT NULL, full_name TEXT NOT NULL,
    hashed_password TEXT NOT NULL, is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW());
INSERT INTO users (email, full_name, hashed_password) VALUES (
    'admin@example.com', 'System Administrator',
    '$2b$12$EixZaYVK1fsbw1ZfbX3OXePaWxn96p36WQoeG6Lruj3vjPGga31lW'
) ON CONFLICT DO NOTHING;
