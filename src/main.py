"""CLI for Student Attendance Portal table sourcing."""
import argparse
import logging
import sys
from pathlib import Path
from .scraper import load_settings, fetch_html, run_pipeline, run_benchmark, ScrapeValidationError


def main():
    parser = argparse.ArgumentParser(description="Extract public structural attendance tables.")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--url", help="Permitted public HTML page URL.")
    group.add_argument("--file", help="Local HTML file to parse.")
    group.add_argument("--benchmark", action="store_true", help="Run local 45,000-row benchmark.")
    parser.add_argument("--settings", default="config/settings.json")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    try:
        cfg = load_settings(args.settings)
        if args.benchmark:
            result = run_benchmark(int(cfg["benchmark_rows"]), cfg["output_dir"], int(cfg["random_seed"]))
        else:
            html = fetch_html(args.url, cfg) if args.url else Path(args.file).read_text(encoding="utf-8")
            result = run_pipeline(html, cfg["output_dir"])
    except (OSError, RuntimeError, ValueError) as exc:
        logging.error("%s", exc)
        return 1
    print("Student Attendance Portal table sourcing completed.")
    print(f"Records processed: {result['records_processed']:,}")
    print(f"Elapsed seconds: {result['elapsed_seconds']}")
    print(f"Records/second: {result['records_per_second']}")
    print(f"Outputs: {cfg['output_dir']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
