# Day 21 – BeautifulSoup Web Sourcing: Student Attendance Portal

A Python project that extracts **structural HTML tables** from publicly accessible web pages using Requests and BeautifulSoup, validates the extracted records, and processes up to **45,000 rows**. It includes a synthetic benchmark fixture so performance can be measured reproducibly without sending 45,000 requests to a public website.

## Responsible-use rules
- Scrape only public pages you are permitted to access.
- Check the target site's Terms of Service and `robots.txt` before running.
- Do not bypass login, paywalls, CAPTCHAs, access controls, or rate limits.
- Use a descriptive User-Agent, conservative request delay, and low request volume.
- Do not collect personal or sensitive student information. Use anonymized/public aggregate attendance tables.
- The default example uses a local HTML fixture and makes no external requests.

## Features
- BeautifulSoup table discovery and extraction (`table`, `thead`, `tbody`, `tr`, `th`, `td`).
- Header normalization, malformed/empty table handling, and schema/input validation.
- Supports HTML from a URL or local file.
- 45,000-row synthetic benchmark mode with elapsed time and throughput reporting.
- CSV and JSON outputs, logging, configurable settings, unit/edge-case tests.
- GitHub Actions on every push and pull request.
- One-command execution after dependency installation.

## Requirements
Python 3.10+. Dependencies: `beautifulsoup4`, `requests`, `pandas`, `lxml`, `pytest`.

## Setup and run

### Windows PowerShell
```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python -m src.main --benchmark
```

### macOS/Linux
```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
python -m src.main --benchmark
```

The benchmark creates and processes 45,000 synthetic table rows locally. It writes `outputs/attendance_records.csv` and `outputs/performance.json`.

### Scrape a permitted public page
```bash
python -m src.main --url https://example.org/public-attendance-table
```
Replace the example URL with a page you are authorized to access. The tool checks configured allowed domains, uses a timeout and request delay, and extracts HTML tables. The default configuration allows only `example.org`; update `config/settings.json` after reviewing the target site's policies.

### Parse a local HTML file
```bash
python -m src.main --file examples/sample_attendance.html
```

## Configuration
Edit `config/settings.json` for allowed domains, timeout, request delay, maximum response size, output directory, benchmark row count, and User-Agent. Configuration is external to the Python source. Never place credentials or tokens in this file.

## Input and output
The extractor requires an HTML table with a header row (`th`) or a first row that can serve as headers. Empty tables and tables with inconsistent row widths are skipped or reported safely. Column names are normalized to lowercase snake_case. Outputs are CSV and JSON.

## Tests
```bash
python -m pytest -q
```
Tests cover table extraction, multiple tables, header normalization, missing/empty tables, inconsistent rows, unsafe/unapproved URLs, and 45,000-row benchmark handling. GitHub Actions runs tests on pushes and pull requests.

## Design notes
1. Keep fetching, parsing, validation, benchmark generation, and CLI orchestration separate.
2. Parse table structure with BeautifulSoup rather than scraping brittle visual layout.
3. Use `requests` timeouts, response-size limits, domain allowlists, and request delays.
4. Use pandas for efficient tabular storage and CSV export.
5. Use a local synthetic fixture for scale testing; never generate load against a public portal.
6. Record actual elapsed time and rows/second on the machine running the project.

## Security check
- No secrets or login credentials are required.
- Only HTTP(S) URLs on configured allowed domains are accepted.
- Reject URL credentials, non-HTTP schemes, oversized responses, and non-success HTTP responses.
- Do not disable TLS certificate verification.
- Do not bypass authentication, anti-bot controls, or site restrictions.
- Treat scraped HTML as untrusted input; export data, do not execute embedded scripts.
- Keep real student data out of public repositories and restrict output access.

## Trade-offs report
- BeautifulSoup provides flexible structural parsing but cannot execute JavaScript; JS-rendered tables will not appear in the downloaded HTML.
- HTML tables are convenient but may be inconsistent, paginated, or semantically poor.
- Domain allowlists and request delays improve safety but require per-target configuration.
- CSV is portable and simple but not ideal for concurrent multi-user systems.
- Synthetic 45,000-row benchmarking proves local processing capacity, not a site's permission or ability to serve that volume.
- A production portal should prefer an official API or authorized data export where available.

## Repository structure
```text
config/settings.json
src/scraper.py
src/main.py
tests/test_scraper.py
examples/sample_attendance.html
docs/DESIGN_AND_TRADEOFFS.md
.github/workflows/tests.yml
requirements.txt
```
