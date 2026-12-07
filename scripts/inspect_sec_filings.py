
import json
import os
import time
from pathlib import Path

import requests
from dotenv import load_dotenv

load_dotenv()

SEC_USER_AGENT = os.getenv("SEC_USER_AGENT")

if not SEC_USER_AGENT or "example.com" in SEC_USER_AGENT:
    raise ValueError(
        "Set a valid SEC_USER_AGENT in your .env file "
        "with your name and contact email."
    )

BASE_URL = "https://data.sec.gov/submissions"

COMPANIES = {
    "MSFT": {
        "name": "Microsoft",
        "cik": "0000789019",
    },
    "NVDA": {
        "name": "NVIDIA",
        "cik": "0001045810",
    },
    "AMZN": {
        "name": "Amazon",
        "cik": "0001018724",
    },
}

PROJECT_ROOT = Path(__file__).resolve().parents[1]

RAW_DIR = PROJECT_ROOT / "data" / "raw" / "sec" / "submissions"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"

RAW_DIR.mkdir(parents=True, exist_ok=True)
PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

session = requests.Session()
session.headers.update({
    "User-Agent": SEC_USER_AGENT,
    "Accept-Encoding": "gzip, deflate",
    "Host": "data.sec.gov",
})


def fetch_company_submissions(cik: str) -> dict:
    """Retrieve a company's filing history from SEC EDGAR."""

    url = f"{BASE_URL}/CIK{cik}.json"

    response = session.get(url, timeout=30)
    response.raise_for_status()

    return response.json()


def get_latest_10k(company: dict, submissions: dict) -> dict | None:
    """Find the latest original Form 10-K in recent filing history."""

    recent = submissions.get("filings", {}).get("recent", {})

    forms = recent.get("form", [])
    accession_numbers = recent.get("accessionNumber", [])
    filing_dates = recent.get("filingDate", [])
    report_dates = recent.get("reportDate", [])
    primary_documents = recent.get("primaryDocument", [])

    for index, form in enumerate(forms):
        if form != "10-K":
            continue

        accession = accession_numbers[index]
        accession_without_dashes = accession.replace("-", "")

        cik_without_leading_zeros = str(int(company["cik"]))

        primary_document = primary_documents[index]

        filing_url = (
            "https://www.sec.gov/Archives/edgar/data/"
            f"{cik_without_leading_zeros}/"
            f"{accession_without_dashes}/"
            f"{primary_document}"
        )

        return {
            "company": company["name"],
            "ticker": next(
                ticker
                for ticker, details in COMPANIES.items()
                if details == company
            ),
            "cik": company["cik"],
            "form": form,
            "accession_number": accession,
            "filing_date": filing_dates[index],
            "report_date": report_dates[index],
            "primary_document": primary_document,
            "filing_url": filing_url,
        }

    return None


def main():
    discovered_filings = []

    for ticker, company in COMPANIES.items():
        print(f"\nInspecting {company['name']} ({ticker})...")

        submissions = fetch_company_submissions(company["cik"])

        raw_file = RAW_DIR / f"{ticker.lower()}_submissions.json"

        raw_file.write_text(
            json.dumps(submissions, indent=2),
            encoding="utf-8",
        )

        filing = get_latest_10k(company, submissions)

        if filing is None:
            print("No recent 10-K found.")
        else:
            discovered_filings.append(filing)

            print(f"Filing date: {filing['filing_date']}")
            print(f"Report date: {filing['report_date']}")
            print(f"Accession: {filing['accession_number']}")
            print(f"Document: {filing['primary_document']}")
            print(f"URL: {filing['filing_url']}")

        # Conservative delay between SEC requests.
        time.sleep(1)

    output_file = PROCESSED_DIR / "sec_filings_metadata.json"

    output_file.write_text(
        json.dumps(discovered_filings, indent=2),
        encoding="utf-8",
    )

    print("\n===================================")
    print(f"Companies inspected: {len(COMPANIES)}")
    print(f"10-K filings discovered: {len(discovered_filings)}")
    print(f"Metadata saved: {output_file}")
    print("===================================")


if __name__ == "__main__":
    main()
