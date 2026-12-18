"""Responsible public HTML table extraction with BeautifulSoup."""
from __future__ import annotations

from pathlib import Path
from urllib.parse import urlparse
import json
import logging
import re
import time

import numpy as np
import pandas as pd
import requests
from bs4 import BeautifulSoup

LOGGER = logging.getLogger(__name__)


class ScrapeValidationError(ValueError):
    """Raised for unsafe URLs or invalid/unusable table data."""


def load_settings(path="config/settings.json"):
    try:
        cfg = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Cannot load settings: {exc}") from exc
    required = {"allowed_domains", "timeout_seconds", "request_delay_seconds",
                "max_response_bytes", "benchmark_rows", "random_seed", "output_dir", "user_agent"}
    missing = required - cfg.keys()
    if missing:
        raise RuntimeError(f"Settings missing keys: {sorted(missing)}")
    if cfg["timeout_seconds"] <= 0 or cfg["max_response_bytes"] <= 0:
        raise RuntimeError("timeout_seconds and max_response_bytes must be positive")
    if cfg["request_delay_seconds"] < 0 or cfg["benchmark_rows"] < 1:
        raise RuntimeError("request_delay_seconds must be non-negative and benchmark_rows positive")
    return cfg


def validate_public_url(url: str, allowed_domains: list[str]) -> str:
    """Allow only credential-free HTTP(S) URLs on explicitly approved domains."""
    if not isinstance(url, str) or not url.strip():
        raise ScrapeValidationError("A non-empty URL is required")
    parsed = urlparse(url.strip())
    if parsed.scheme not in {"http", "https"}:
        raise ScrapeValidationError("Only HTTP and HTTPS URLs are allowed")
    if not parsed.hostname or parsed.username or parsed.password:
        raise ScrapeValidationError("URL must have a hostname and must not contain credentials")
    host = parsed.hostname.lower().rstrip(".")
    approved = [d.lower().rstrip(".") for d in allowed_domains]
    if not any(host == domain or host.endswith("." + domain) for domain in approved):
        raise ScrapeValidationError(f"Host '{host}' is not in the configured allowed_domains list")
    return url.strip()


def normalize_header(value: str, index: int) -> str:
    value = re.sub(r"\s+", " ", str(value or "")).strip().lower()
    value = re.sub(r"[^a-z0-9]+", "_", value).strip("_")
    return value or f"column_{index + 1}"


def extract_tables(html: str) -> list[pd.DataFrame]:
    """Extract all well-formed non-empty HTML tables into DataFrames."""
    if not isinstance(html, str) or not html.strip():
        raise ScrapeValidationError("HTML content is empty")
    soup = BeautifulSoup(html, "html.parser")
    results = []
    for table in soup.find_all("table"):
        rows = table.find_all("tr")
        if not rows:
            continue
        parsed_rows = []
        for row in rows:
            cells = row.find_all(["th", "td"], recursive=False)
            if cells:
                parsed_rows.append([cell.get_text(" ", strip=True) for cell in cells])
        if len(parsed_rows) < 2:
            continue
        header_row_index = next(
            (i for i, row in enumerate(rows)
             if row.find_all("th", recursive=False)), None
        )
        # Rebuild row values in the same order, using the first row as header if no TH exists.
        raw_rows = []
        raw_headers = None
        for row in rows:
            cells = row.find_all(["th", "td"], recursive=False)
            if not cells:
                continue
            values = [c.get_text(" ", strip=True) for c in cells]
            if raw_headers is None and row.find_all("th", recursive=False):
                raw_headers = values
            else:
                raw_rows.append(values)
        if raw_headers is None:
            raw_headers = parsed_rows[0]
            raw_rows = parsed_rows[1:]
        width = len(raw_headers)
        if width == 0:
            continue
        # Ignore malformed rows with a different number of cells; do not silently shift columns.
        valid_rows = [r for r in raw_rows if len(r) == width]
        if not valid_rows:
            continue
        headers = [normalize_header(h, i) for i, h in enumerate(raw_headers)]
        # Ensure duplicate headers are unique and stable.
        seen = {}
        unique_headers = []
        for h in headers:
            seen[h] = seen.get(h, 0) + 1
            unique_headers.append(h if seen[h] == 1 else f"{h}_{seen[h]}")
        results.append(pd.DataFrame(valid_rows, columns=unique_headers))
    if not results:
        raise ScrapeValidationError("No usable structural HTML tables were found")
    return results


def fetch_html(url: str, settings: dict, session=None) -> str:
    safe_url = validate_public_url(url, settings["allowed_domains"])
    client = session or requests.Session()
    headers = {"User-Agent": settings["user_agent"], "Accept": "text/html"}
    time.sleep(float(settings["request_delay_seconds"]))
    try:
        with client.get(safe_url, headers=headers, timeout=float(settings["timeout_seconds"]),
                        stream=True, allow_redirects=False) as response:
            response.raise_for_status()
            content_type = response.headers.get("Content-Type", "")
            if "text/html" not in content_type.lower():
                raise ScrapeValidationError("Target response is not HTML")
            chunks, total = [], 0
            for chunk in response.iter_content(chunk_size=65536):
                if not chunk:
                    continue
                total += len(chunk)
                if total > int(settings["max_response_bytes"]):
                    raise ScrapeValidationError("HTML response exceeds configured maximum size")
                chunks.append(chunk)
            encoding = response.encoding or "utf-8"
            return b"".join(chunks).decode(encoding, errors="replace")
    except requests.RequestException as exc:
        raise RuntimeError(f"Public page request failed: {exc}") from exc


def benchmark_frame(n_rows=45000, seed=21):
    if not isinstance(n_rows, int) or n_rows < 1:
        raise ValueError("n_rows must be a positive integer")
    rng = np.random.default_rng(seed)
    return pd.DataFrame({
        "student_id": rng.integers(10001, 12001, n_rows),
        "attendance_date": pd.Timestamp("2026-01-01") + pd.to_timedelta(
            rng.integers(0, 180, n_rows), unit="D"),
        "status": rng.choice(["Present", "Absent", "Late"], n_rows, p=[0.78, 0.16, 0.06]),
        "class_section": rng.choice(["A", "B", "C", "D"], n_rows)
    })


def validate_records(df: pd.DataFrame) -> pd.DataFrame:
    required = {"student_id", "attendance_date", "status", "class_section"}
    missing = required - set(df.columns)
    if missing:
        raise ScrapeValidationError(f"Extracted table missing required columns: {sorted(missing)}")
    if df.empty:
        raise ScrapeValidationError("Extracted attendance table has no records")
    result = df.copy()
    result.columns = [normalize_header(c, i) for i, c in enumerate(result.columns)]
    for col in required:
        if result[col].isna().any() or (result[col].astype(str).str.strip() == "").any():
            raise ScrapeValidationError(f"Required field '{col}' contains blank values")
    result["status"] = result["status"].astype(str).str.strip().str.title()
    invalid = set(result["status"].unique()) - {"Present", "Absent", "Late"}
    if invalid:
        raise ScrapeValidationError(f"Unsupported attendance status values: {sorted(invalid)}")
    try:
        result["attendance_date"] = pd.to_datetime(result["attendance_date"], errors="raise")
    except (ValueError, TypeError) as exc:
        raise ScrapeValidationError("attendance_date contains invalid dates") from exc
    return result


def run_pipeline(html: str, output_dir="outputs") -> dict:
    started = time.perf_counter()
    tables = extract_tables(html)
    valid_tables = []
    for table in tables:
        try:
            valid_tables.append(validate_records(table))
        except ScrapeValidationError as exc:
            LOGGER.warning("Skipping table that does not match attendance schema: %s", exc)
    if not valid_tables:
        raise ScrapeValidationError("No extracted table matched the attendance schema")
    combined = pd.concat(valid_tables, ignore_index=True)
    elapsed = time.perf_counter() - started
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    combined.to_csv(out / "attendance_records.csv", index=False)
    metrics = {
        "records_processed": int(len(combined)),
        "tables_used": len(valid_tables),
        "elapsed_seconds": round(elapsed, 4),
        "records_per_second": round(len(combined) / elapsed, 2) if elapsed else None,
        "timing_note": "Measured locally; varies by hardware and source HTML size."
    }
    (out / "performance.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    return metrics


def run_benchmark(n_rows=45000, output_dir="outputs", seed=21):
    started = time.perf_counter()
    records = benchmark_frame(n_rows, seed)
    records = validate_records(records)
    # Include a vectorized summary operation in the benchmark workload.
    summary = records.groupby(["student_id", "status"]).size().unstack(fill_value=0)
    elapsed = time.perf_counter() - started
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    records.to_csv(out / "attendance_records.csv", index=False)
    summary.to_csv(out / "attendance_summary.csv")
    metrics = {
        "records_processed": int(len(records)),
        "unique_students": int(records["student_id"].nunique()),
        "elapsed_seconds": round(elapsed, 4),
        "records_per_second": round(len(records) / elapsed, 2) if elapsed else None,
        "mode": "local_synthetic_benchmark",
        "timing_note": "This measures local parsing/validation/aggregation, not public-site download speed."
    }
    (out / "performance.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    return metrics
