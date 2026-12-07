


import hashlib
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

import requests
from dotenv import load_dotenv

load_dotenv()

SEC_USER_AGENT = os.getenv("SEC_USER_AGENT")

if not SEC_USER_AGENT or "example.com" in SEC_USER_AGENT:
    raise ValueError("Configure SEC_USER_AGENT in .env")

PROJECT_ROOT = Path(__file__).resolve().parents[1]

METADATA_FILE = (
    PROJECT_ROOT / "data" / "processed" / "sec_filings_metadata.json"
)

FILINGS_DIR = PROJECT_ROOT / "data" / "raw" / "sec" / "filings"

MANIFEST_FILE = (
    PROJECT_ROOT / "data" / "processed" / "sec_download_manifest.json"
)

session = requests.Session()
session.headers.update({
    "User-Agent": SEC_USER_AGENT,
    "Accept-Encoding": "gzip, deflate",
})


def calculate_sha256(file_path: Path) -> str:
    """Calculate the SHA-256 checksum of a downloaded file."""

    digest = hashlib.sha256()

    with file_path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)

    return digest.hexdigest()


def download_filing(filing: dict) -> dict:
    """Download and validate one original SEC HTML filing."""

    ticker = filing["ticker"]
    accession = filing["accession_number"]
    document = filing["primary_document"]
    url = filing["filing_url"]

    parsed_url = urlparse(url)

    if parsed_url.scheme != "https" or parsed_url.hostname != "www.sec.gov":
        raise ValueError(f"Unexpected SEC URL: {url}")

    destination_dir = FILINGS_DIR / ticker / accession
    destination_dir.mkdir(parents=True, exist_ok=True)

    destination = destination_dir / document
    temporary_file = destination.with_suffix(destination.suffix + ".part")

    if destination.exists():
        print(f"Already downloaded: {destination}")
    else:
        print(f"Downloading {ticker}: {document}")

        response = session.get(
            url,
            timeout=(10, 90),
            stream=True,
        )
        response.raise_for_status()

        content_type = response.headers.get("Content-Type", "").lower()

        if "html" not in content_type and "text" not in content_type:
            raise ValueError(
                f"Unexpected content type for {ticker}: {content_type}"
            )

        try:
            with temporary_file.open("wb") as output:
                for chunk in response.iter_content(chunk_size=1024 * 1024):
                    if chunk:
                        output.write(chunk)

            if temporary_file.stat().st_size == 0:
                raise ValueError(f"Empty filing downloaded for {ticker}")

            with temporary_file.open("rb") as source:
                beginning = source.read(4096).lower()

            if b"<html" not in beginning and b"<!doctype html" not in beginning:
                raise ValueError(
                    f"Downloaded content does not look like HTML: {ticker}"
                )

            temporary_file.replace(destination)

        finally:
            temporary_file.unlink(missing_ok=True)
            response.close()

    return {
        **filing,
        "local_path": str(destination.relative_to(PROJECT_ROOT)),
        "file_size_bytes": destination.stat().st_size,
        "sha256": calculate_sha256(destination),
        "downloaded_at": datetime.now(timezone.utc).isoformat(),
        "download_status": "success",
    }


def main():
    with METADATA_FILE.open(encoding="utf-8") as file:
        filings = json.load(file)

    manifest = []

    for index, filing in enumerate(filings):
        try:
            result = download_filing(filing)
            manifest.append(result)

            print(f"Success: {filing['ticker']}")
            print(f"Size: {result['file_size_bytes']:,} bytes")
            print(f"SHA-256: {result['sha256']}")

        except requests.RequestException as error:
            print(f"HTTP error for {filing['ticker']}: {error}")
        except (ValueError, OSError, KeyError) as error:
            print(f"Processing error for {filing['ticker']}: {error}")

        if index < len(filings) - 1:
            time.sleep(1)

    MANIFEST_FILE.parent.mkdir(parents=True, exist_ok=True)

    MANIFEST_FILE.write_text(
        json.dumps(manifest, indent=2),
        encoding="utf-8",
    )

    print("\n========== DOWNLOAD SUMMARY ==========")
    print(f"Expected filings: {len(filings)}")
    print(f"Successful downloads: {len(manifest)}")
    print(f"Manifest: {MANIFEST_FILE}")

    if len(manifest) != len(filings):
        raise RuntimeError("Some filings were not downloaded successfully.")


if __name__ == "__main__":
    main()
