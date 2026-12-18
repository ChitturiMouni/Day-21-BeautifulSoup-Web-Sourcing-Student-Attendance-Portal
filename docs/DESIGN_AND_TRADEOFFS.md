# Design Notes, Security Review, and Trade-offs

## Architecture
- `fetch_html`: bounded HTTP fetch with timeout, content-type check, response size cap, and no redirects.
- `extract_tables`: BeautifulSoup structural parsing of table rows and cells.
- `validate_records`: schema, blank values, status, and date checks.
- `run_pipeline`: combines valid attendance tables and writes outputs.
- `run_benchmark`: creates 45,000 local synthetic rows and measures processing performance.
- `main`: command-line orchestration and user-friendly errors.

## Security
- Explicit host allowlist prevents accidental requests to arbitrary domains.
- Only HTTP(S) URLs without embedded credentials are accepted.
- No authentication bypass, CAPTCHA bypass, proxy rotation, or TLS verification disabling.
- HTTP timeout and maximum response size constrain resource use.
- Redirects are disabled to avoid an approved host redirecting to an unapproved host.
- Public web content is untrusted. Do not execute scripts or trust scraped values.
- Avoid scraping personal attendance records. Use anonymized or aggregate data and comply with privacy rules.

## Edge cases
- Empty HTML, no tables, header-only tables, missing columns, blank required cells, invalid dates, unsupported status labels, malformed row widths, unsafe URLs, non-HTML responses, oversized responses, and request failures.

## Trade-offs
| Choice | Advantage | Limitation |
|---|---|---|
| BeautifulSoup | Simple structural HTML parsing | Does not execute JavaScript |
| Domain allowlist | Reduces accidental/unauthorized targets | Requires configuration per approved site |
| Request delay and timeout | Responsible, bounded requests | Slower extraction |
| CSV output | Portable and easy to inspect | Not a transactional multi-user store |
| Local 45k benchmark | Reproducible, no external load | Does not measure a real website's download latency |
| Skip malformed rows | Prevents shifted columns | May omit incomplete source records; logs should be reviewed |

## Production guidance
Prefer official APIs or downloadable datasets when offered. Before enabling a target, review its Terms of Service and robots.txt. Add monitoring, provenance/source URL tracking, retention policy, access controls, and privacy review before handling real student data.
