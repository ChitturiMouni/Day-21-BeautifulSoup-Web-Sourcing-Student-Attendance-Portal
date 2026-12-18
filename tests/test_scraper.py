import pytest
import pandas as pd
from src.scraper import (
    ScrapeValidationError, extract_tables, validate_public_url, validate_records,
    benchmark_frame, run_benchmark
)

SAMPLE = """<html><body><table>
<thead><tr><th>Student ID</th><th>Attendance Date</th><th>Status</th><th>Class Section</th></tr></thead>
<tbody>
<tr><td>101</td><td>2026-01-01</td><td>Present</td><td>A</td></tr>
<tr><td>102</td><td>2026-01-02</td><td>Absent</td><td>B</td></tr>
</tbody></table></body></html>"""


def test_extracts_structural_table_and_normalizes_headers():
    tables = extract_tables(SAMPLE)
    assert len(tables) == 1
    assert list(tables[0].columns) == ["student_id", "attendance_date", "status", "class_section"]
    assert len(tables[0]) == 2


def test_supports_multiple_tables():
    html = SAMPLE.replace("</body>", SAMPLE.split("<body>")[1].split("</body>")[0] + "</body>")
    assert len(extract_tables(html)) == 2


def test_rejects_empty_html():
    with pytest.raises(ScrapeValidationError, match="empty"):
        extract_tables("  ")


def test_rejects_html_without_tables():
    with pytest.raises(ScrapeValidationError, match="No usable"):
        extract_tables("<html><p>no table</p></html>")


def test_rejects_unapproved_domain():
    with pytest.raises(ScrapeValidationError, match="not in"):
        validate_public_url("https://not-example.com/data", ["example.org"])


def test_rejects_non_http_scheme():
    with pytest.raises(ScrapeValidationError, match="HTTP"):
        validate_public_url("file:///etc/passwd", ["example.org"])


def test_rejects_url_credentials():
    with pytest.raises(ScrapeValidationError, match="credentials"):
        validate_public_url("https://user:pass@example.org/table", ["example.org"])


def test_validates_attendance_rows():
    df = extract_tables(SAMPLE)[0]
    clean = validate_records(df)
    assert len(clean) == 2
    assert pd.api.types.is_datetime64_any_dtype(clean["attendance_date"])


def test_rejects_unknown_status():
    df = extract_tables(SAMPLE)[0]
    df.loc[0, "status"] = "Unknown"
    with pytest.raises(ScrapeValidationError, match="Unsupported"):
        validate_records(df)


def test_benchmark_handles_45000_rows(tmp_path):
    result = run_benchmark(45000, tmp_path, 21)
    assert result["records_processed"] == 45000
    assert (tmp_path / "performance.json").is_file()
    assert (tmp_path / "attendance_records.csv").is_file()


def test_benchmark_rejects_nonpositive_count():
    with pytest.raises(ValueError):
        benchmark_frame(0)
