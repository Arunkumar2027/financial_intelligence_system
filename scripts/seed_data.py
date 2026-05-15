"""
scripts/seed_data.py

Seeds the vector store and document registry with realistic
synthetic financial data for development and demo purposes.
"""
from __future__ import annotations

import random
import uuid
from datetime import datetime, timedelta

COMPANIES = [
    ("Apple Inc.", "AAPL"), ("Microsoft Corp.", "MSFT"), ("Amazon.com Inc.", "AMZN"),
    ("Alphabet Inc.", "GOOGL"), ("Meta Platforms", "META"), ("Tesla Inc.", "TSLA"),
    ("NVIDIA Corp.", "NVDA"), ("JPMorgan Chase", "JPM"), ("Johnson & Johnson", "JNJ"),
    ("Berkshire Hathaway", "BRK.A"),
]

RISK_LEVELS = ["low", "medium", "high", "critical"]
DOC_TYPES = ["annual_report", "quarterly_report", "sec_filing", "risk_disclosure"]


def generate_mock_document(company: tuple[str, str], year: int, quarter: int | None = None) -> dict:
    name, ticker = company
    base_rev = random.uniform(5_000, 200_000)
    margin = random.uniform(0.05, 0.35)
    risk_score = random.uniform(0.1, 0.9)

    return {
        "document_id": str(uuid.uuid4()),
        "company_name": name,
        "ticker": ticker,
        "fiscal_year": year,
        "fiscal_quarter": quarter,
        "revenue_m": round(base_rev, 1),
        "net_income_m": round(base_rev * margin, 1),
        "risk_score": round(risk_score, 3),
        "risk_level": (
            "critical" if risk_score >= 0.9 else
            "high" if risk_score >= 0.7 else
            "medium" if risk_score >= 0.4 else "low"
        ),
        "document_type": random.choice(DOC_TYPES),
        "created_at": (
            datetime.utcnow() - timedelta(days=random.randint(0, 365))
        ).isoformat(),
    }


def main() -> None:
    print("🌱  Generating synthetic seed data...")
    records = []
    for company in COMPANIES:
        for year in [2021, 2022, 2023]:
            records.append(generate_mock_document(company, year))
        for q in [1, 2, 3, 4]:
            records.append(generate_mock_document(company, 2023, q))

    print(f"   Generated {len(records)} synthetic document records")

    # In a real setup, these would be inserted into PostgreSQL
    # and embeddings pushed to ChromaDB via the pipeline.
    for rec in records[:5]:
        print(f"   • {rec['company_name']} {rec['fiscal_year']} "
              f"— Risk: {rec['risk_level']} ({rec['risk_score']:.2f})")

    print("\n✅  Seed data ready. Connect a real DB to persist.")


if __name__ == "__main__":
    main()
