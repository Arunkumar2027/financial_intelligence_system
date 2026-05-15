"""
scripts/ingest_sample_docs.py

Demonstrates end-to-end pipeline execution by ingesting the
bundled sample financial documents via the REST API.

Usage:
    python scripts/ingest_sample_docs.py [--api-url http://localhost:8000]
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import httpx

SAMPLE_DOCS_DIR = Path(__file__).parent.parent / "data" / "sample_docs"
API_BASE = "http://localhost:8000/api/v1"


def upload_document(client: httpx.Client, filepath: Path) -> dict:
    with filepath.open("rb") as fh:
        resp = client.post(
            f"{API_BASE}/documents/upload",
            files={"file": (filepath.name, fh, "application/octet-stream")},
            timeout=60,
        )
    resp.raise_for_status()
    return resp.json()


def poll_status(client: httpx.Client, document_id: str, timeout: int = 120) -> dict:
    deadline = time.time() + timeout
    while time.time() < deadline:
        resp = client.get(f"{API_BASE}/documents/{document_id}/status", timeout=10)
        data = resp.json()
        status = data.get("status", "")
        progress = data.get("progress_percent", 0)
        print(f"  [{progress:5.1f}%] {status}", end="\r", flush=True)
        if status in ("completed", "failed"):
            print()
            return data
        time.sleep(3)
    print("\n  ⏱  Timeout waiting for processing")
    return {}


def main(api_url: str) -> None:
    global API_BASE
    API_BASE = f"{api_url}/api/v1"

    docs = list(SAMPLE_DOCS_DIR.glob("*"))
    if not docs:
        print("No sample documents found in data/sample_docs/")
        print("Creating a demo document...")
        demo = SAMPLE_DOCS_DIR / "acme_annual_report_2023.txt"
        SAMPLE_DOCS_DIR.mkdir(parents=True, exist_ok=True)
        demo.write_text(DEMO_DOCUMENT)
        docs = [demo]

    print(f"\n🚀  Ingesting {len(docs)} document(s) via {API_BASE}\n")

    with httpx.Client() as client:
        for doc_path in docs:
            print(f"📄  Uploading: {doc_path.name}")
            try:
                upload_resp = upload_document(client, doc_path)
                doc_id = upload_resp["document_id"]
                print(f"  ✅  Accepted — ID: {doc_id}")

                final = poll_status(client, doc_id)
                if final.get("status") == "completed":
                    print(f"  🎉  Completed! Report: {API_BASE}/reports/{doc_id}/html")
                elif final.get("status") == "failed":
                    print(f"  ❌  Failed: {final.get('error_message')}")
                print()
            except Exception as exc:
                print(f"  ❌  Error: {exc}\n")


DEMO_DOCUMENT = """\
ACME CORPORATION — ANNUAL REPORT 2023
Form 10-K

BUSINESS OVERVIEW
Acme Corporation is a diversified industrial conglomerate with operations spanning
manufacturing, logistics, and technology services across 42 countries.

FINANCIAL HIGHLIGHTS
Total Revenue:               $8,450 million  (+12% YoY)
Gross Profit:                $3,180 million  (margin: 37.6%)
Operating Income (EBIT):     $1,240 million
EBITDA:                      $1,680 million  (margin: 19.9%)
Net Income:                  $890 million    (+8% YoY)
Earnings Per Share (EPS):    $4.45

BALANCE SHEET
Total Assets:                $24,600 million
Total Liabilities:           $14,760 million
Shareholders' Equity:         $9,840 million
Debt-to-Equity Ratio:         1.50x
Current Ratio:                1.8x

CASH FLOW
Operating Cash Flow:         $1,420 million
Capital Expenditures:         ($340 million)
Free Cash Flow:              $1,080 million
Cash & Equivalents:          $2,100 million

RISK FACTORS
1. INTEREST RATE RISK
   A 100bps increase in rates would increase annual interest expense by approximately
   $85 million, given our variable-rate credit facilities.

2. REGULATORY COMPLIANCE RISK
   Increased ESG reporting requirements in the EU and proposed SEC climate disclosure
   rules may require significant compliance investment estimated at $40–60 million.

3. SUPPLY CHAIN CONCENTRATION RISK
   Approximately 35% of our raw material inputs are sourced from a single geographic
   region; disruptions could materially affect production schedules.

4. CYBERSECURITY RISK
   As a digitally-integrated manufacturer, we face ongoing cybersecurity threats.
   We have invested $120 million in cybersecurity infrastructure over the past three years.

5. FOREIGN EXCHANGE RISK
   With 58% of revenue derived outside the United States, currency volatility
   represents a material exposure; a 10% USD appreciation would reduce revenue by ~$490M.

FORWARD-LOOKING STATEMENTS
Management expects revenue growth of 8–11% for FY2024, driven by continued expansion
in APAC markets and the launch of Acme AI Solutions in Q2 2024.
"""

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Ingest sample financial documents")
    parser.add_argument("--api-url", default="http://localhost:8000", help="API base URL")
    args = parser.parse_args()
    main(args.api_url)
