#!/usr/bin/env python3
"""Zero-dependency CLI starter for the DailyMed Drug Labels Scraper Apify Actor.

Usage:
    export APIFY_TOKEN="apify_api_..."
    python3 python/dailymed_cli.py
    python3 python/dailymed_cli.py --drug-name metformin --max-results 5
    python3 python/dailymed_cli.py --drug-name "" --max-results 20 --csv labels.csv
    python3 python/dailymed_cli.py --dry-run
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import os
import re
import sys
from datetime import date, datetime, timezone
from typing import Any, Dict, List, Optional
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ACTOR_ID = "benthepythondev~dailymed-drug-labels-scraper"
API_BASE = "https://api.apify.com/v2"
PRODUCT_URL = "https://apify.com/benthepythondev/dailymed-drug-labels-scraper"
TOKEN_URL = "https://console.apify.com/settings/integrations"
LABEL_URL_BASE = "https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid="
DEFAULT_DRUG_NAME = "aspirin"
DEFAULT_MAX_RESULTS = 3
MAX_RESULTS_LIMIT = 1000
START_EVENT_USD = 0.00005
RESULT_EVENT_USD = 0.002
DEFAULT_MEMORY_MB = 512

ACTOR_FIELDS = [
    "set_id",
    "title",
    "spl_version",
    "published_date",
    "label_url",
    "source",
    "scraped_at",
]

DERIVED_FIELDS = [
    "published_iso_date",
    "label_age_days",
    "labeler",
    "product_title",
    "ingredient",
    "records_returned",
    "newest_published_date",
    "oldest_published_date",
    "distinct_labelers",
    "max_spl_version",
]

CSV_COLUMNS = ACTOR_FIELDS + DERIVED_FIELDS

MONTHS = {
    "jan": 1,
    "feb": 2,
    "mar": 3,
    "apr": 4,
    "may": 5,
    "jun": 6,
    "jul": 7,
    "aug": 8,
    "sep": 9,
    "oct": 10,
    "nov": 11,
    "dec": 12,
}

DATE_RE = re.compile(r"^([A-Za-z]{3})\s+(\d{1,2}),\s+(\d{4})$")
LABELER_RE = re.compile(r"\[([^\[\]]+)\]\s*$")
PAREN_RE = re.compile(r"\(([^()]*)\)")


def build_input(
    max_results: Any = DEFAULT_MAX_RESULTS, drug_name: Any = DEFAULT_DRUG_NAME
) -> Dict[str, Any]:
    """Build the Actor input object, keeping only values the input schema accepts."""
    try:
        max_int = int(max_results)
    except (TypeError, ValueError):
        max_int = DEFAULT_MAX_RESULTS
    payload: Dict[str, Any] = {"maxResults": max(1, min(MAX_RESULTS_LIMIT, max_int))}
    text = "" if drug_name is None else str(drug_name).strip()
    if text:
        payload["drugName"] = text
    return payload


def estimate_cap(actor_input: Dict[str, Any], memory_mb: int = DEFAULT_MEMORY_MB) -> float:
    """Worst-case Free-plan charge: start events plus one result per allowed record."""
    results = max(0, int(actor_input.get("maxResults", 0) or 0))
    start_events = max(1, math.ceil(int(memory_mb) / 1024))
    return round(start_events * START_EVENT_USD + results * RESULT_EVENT_USD, 6)


def build_run_url(
    max_charge_usd: Optional[float] = None,
    timeout_secs: Optional[int] = None,
    memory_mb: Optional[int] = None,
    api_base: str = API_BASE,
) -> str:
    params: Dict[str, Any] = {}
    if max_charge_usd is not None:
        params["maxTotalChargeUsd"] = f"{float(max_charge_usd):.5f}"
    if timeout_secs is not None:
        params["timeout"] = int(timeout_secs)
    if memory_mb is not None:
        params["memory"] = int(memory_mb)
    query = f"?{urlencode(params)}" if params else ""
    return f"{api_base}/acts/{ACTOR_ID}/run-sync-get-dataset-items{query}"


def _parse_iso(value: Any) -> Optional[datetime]:
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def parse_published_date(value: Any) -> Optional[date]:
    """Parse DailyMed's published_date text such as 'Dec 16, 2026'."""
    if value is None:
        return None
    text = str(value).strip()
    match = DATE_RE.match(text)
    if not match:
        return None
    month = MONTHS.get(match.group(1).lower())
    if not month:
        return None
    try:
        return date(int(match.group(3)), month, int(match.group(2)))
    except ValueError:
        return None


def published_iso_date(value: Any) -> Optional[str]:
    parsed = parse_published_date(value)
    return parsed.isoformat() if parsed else None


def label_age_days(published_date: Any, scraped_at: Any) -> Optional[int]:
    published = parse_published_date(published_date)
    scraped = _parse_iso(scraped_at)
    if published is None or scraped is None:
        return None
    return max(0, (scraped.date() - published).days)


def parse_title(title: Any) -> Dict[str, Optional[str]]:
    """Split 'PRODUCT (INGREDIENT) FORM [LABELER]' style SPL titles safely."""
    if title is None:
        return {"labeler": None, "product_title": None, "ingredient": None}
    text = str(title).strip()
    if not text:
        return {"labeler": None, "product_title": None, "ingredient": None}
    labeler: Optional[str] = None
    head = text
    match = LABELER_RE.search(text)
    if match:
        labeler = match.group(1).strip() or None
        head = text[: match.start()].strip()
    groups = [group.strip() for group in PAREN_RE.findall(head) if group.strip()]
    return {
        "labeler": labeler,
        "product_title": head or None,
        "ingredient": groups[-1] if groups else None,
    }


def _integer(value: Any) -> Optional[int]:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    text = str(value).strip()
    if not text:
        return None
    try:
        return int(text)
    except ValueError:
        return None


def _row_fields(row: Dict[str, Any]) -> Dict[str, Any]:
    title_fields = parse_title(row.get("title"))
    return {
        "published_iso_date": published_iso_date(row.get("published_date")),
        "label_age_days": label_age_days(row.get("published_date"), row.get("scraped_at")),
        "labeler": title_fields["labeler"],
        "product_title": title_fields["product_title"],
        "ingredient": title_fields["ingredient"],
    }


def run_stats(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    dates = [row.get("published_iso_date") for row in rows if row.get("published_iso_date")]
    labelers = {row.get("labeler") for row in rows if row.get("labeler")}
    versions = [
        value for value in (_integer(row.get("spl_version")) for row in rows) if value is not None
    ]
    return {
        "records_returned": len(rows),
        "newest_published_date": max(dates) if dates else None,
        "oldest_published_date": min(dates) if dates else None,
        "distinct_labelers": len(labelers),
        "max_spl_version": max(versions) if versions else None,
    }


def normalize_rows(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Keep every Actor field, drop any no_results sentinel row, and add derived fields."""
    normalized: List[Dict[str, Any]] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        # The current Actor fails a run when nothing matches; drop a sentinel if a future build writes one.
        if row.get("status") == "no_results" and not row.get("set_id"):
            continue
        normalized.append({**row, **_row_fields(row)})
    stats = run_stats(normalized)
    return [{**row, **stats} for row in normalized]


def normalize_row(row: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    rows = normalize_rows([row])
    return rows[0] if rows else None


def flatten_row(row: Dict[str, Any]) -> Dict[str, Any]:
    return {column: row.get(column) for column in CSV_COLUMNS}


def write_csv(rows: List[Dict[str, Any]], path: str) -> None:
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        for row in rows:
            writer.writerow(flatten_row(row))


def fetch(
    actor_input: Dict[str, Any],
    token: str,
    max_charge_usd: Optional[float] = None,
    timeout_secs: Optional[int] = None,
    memory_mb: Optional[int] = None,
) -> List[Dict[str, Any]]:
    url = build_run_url(
        max_charge_usd=max_charge_usd,
        timeout_secs=timeout_secs,
        memory_mb=memory_mb,
    )
    body = json.dumps(actor_input).encode("utf-8")
    request = Request(
        url,
        data=body,
        method="POST",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "starter-dailymed-drug-labels-scraper/1.0",
        },
    )
    try:
        with urlopen(request, timeout=900) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:500]
        raise RuntimeError(f"Apify API returned HTTP {exc.code}: {detail}") from exc
    except URLError as exc:
        raise RuntimeError(f"Could not reach the Apify API: {exc.reason}") from exc
    if not isinstance(payload, list):
        raise RuntimeError(f"Unexpected response from the Apify API: {str(payload)[:500]}")
    return payload


def summarize(rows: List[Dict[str, Any]]) -> str:
    if not rows:
        return "0 label records returned"
    stats = run_stats(rows)
    summary = f"{stats['records_returned']} label record(s)"
    if stats["newest_published_date"]:
        summary += f", published {stats['oldest_published_date']} to {stats['newest_published_date']}"
    summary += f", {stats['distinct_labelers']} labeler(s)"
    return summary


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Look up DailyMed drug label SPL metadata with the DailyMed Drug Labels Scraper Apify Actor.",
        epilog=f"Actor page: {PRODUCT_URL}",
    )
    parser.add_argument(
        "--drug-name",
        default=DEFAULT_DRUG_NAME,
        help='Drug name filter sent as drug_name (default "aspirin"; pass "" for newest labels across all drugs)',
    )
    parser.add_argument(
        "--max-results",
        type=int,
        default=DEFAULT_MAX_RESULTS,
        help="Maximum records saved by the Actor, 1-1000 (default 3; DailyMed returns at most 100 per page)",
    )
    parser.add_argument(
        "--max-charge",
        type=float,
        default=None,
        help="Apify maxTotalChargeUsd cap; defaults to the computed worst case",
    )
    parser.add_argument("--timeout", type=int, default=None, help="Apify run timeout in seconds")
    parser.add_argument(
        "--memory",
        type=int,
        default=DEFAULT_MEMORY_MB,
        help="Apify run memory in MB (default 512)",
    )
    parser.add_argument(
        "--token",
        default=None,
        help="Apify token (default: APIFY_TOKEN environment variable)",
    )
    parser.add_argument("--output", default=None, help="Write the full JSON rows to this file")
    parser.add_argument("--csv", dest="csv_path", default=None, help="Write a flat CSV to this file")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print the request without calling Apify",
    )
    return parser.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)
    if args.memory < 128:
        print("Input error: --memory must be at least 128", file=sys.stderr)
        return 2
    payload = build_input(max_results=args.max_results, drug_name=args.drug_name)
    computed_cap = estimate_cap(payload, args.memory)
    cap = args.max_charge if args.max_charge is not None else computed_cap
    if cap <= 0:
        print("Input error: --max-charge must be greater than 0", file=sys.stderr)
        return 2
    url = build_run_url(max_charge_usd=cap, timeout_secs=args.timeout, memory_mb=args.memory)
    if args.dry_run:
        print(
            json.dumps(
                {
                    "url": url,
                    "input": payload,
                    "max_total_charge_usd": cap,
                    "estimated_max_charge_usd": computed_cap,
                },
                indent=2,
            )
        )
        return 0
    token = args.token or os.environ.get("APIFY_TOKEN", "")
    if not token:
        print(
            f"Missing APIFY_TOKEN. Get a free token at {TOKEN_URL} and export APIFY_TOKEN.",
            file=sys.stderr,
        )
        return 2
    try:
        rows = fetch(
            payload,
            token,
            max_charge_usd=cap,
            timeout_secs=args.timeout,
            memory_mb=args.memory,
        )
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    normalized = normalize_rows(rows)
    if args.output:
        with open(args.output, "w", encoding="utf-8") as handle:
            json.dump(normalized, handle, indent=2, ensure_ascii=False)
            handle.write("\n")
    if args.csv_path:
        write_csv(normalized, args.csv_path)
    if args.output or args.csv_path:
        print(summarize(normalized), file=sys.stderr)
        if args.output:
            print(f"JSON: {args.output}", file=sys.stderr)
        if args.csv_path:
            print(f"CSV: {args.csv_path}", file=sys.stderr)
    else:
        print(json.dumps(normalized, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
