"""
ingestion/runner.py
===================
Orchestrator. Reads config.indicators, routes each one to the right fetcher,
writes results to SQLite. Run from the project root:

    python -m ingestion.runner              # everything auto-fetchable
    python -m ingestion.runner --only fred  # one source
    python -m ingestion.runner --keys soi usdinr copper_gold

`manual` indicators are skipped automatically (no fetcher), so a daily cron is
safe — it pulls what it can and leaves the rest untouched in the DB.
"""

import argparse
import logging

from config.indicators import INDICATORS, Indicator
from storage import db

from .fred_fetcher import FredFetcher
from .rbi_fetcher import RbiFileFetcher
from .soi_fetcher import SoiFetcher
from .yfinance_fetcher import YFinanceFetcher

log = logging.getLogger("runner")

FETCHERS = {
    "fred": FredFetcher,
    "yfinance": YFinanceFetcher,
    "soi": SoiFetcher,
    "rbi_file": RbiFileFetcher,
    # "manual" intentionally has no fetcher
}


def run(indicators: list[Indicator]) -> dict:
    cache: dict = {}
    summary = {"written": 0, "ok": 0, "skipped": 0, "failed": 0}

    for ind in indicators:
        fetcher_cls = FETCHERS.get(ind.source)
        if fetcher_cls is None:
            summary["skipped"] += 1
            continue
        fetcher = cache.setdefault(ind.source, fetcher_cls())
        frame = fetcher.fetch(ind)
        if frame is None or frame.empty:
            summary["failed"] += 1
            continue
        n = db.upsert(ind.key, frame)
        summary["written"] += n
        summary["ok"] += 1

    log.info("DONE  ok=%(ok)d  written=%(written)d  failed=%(failed)d  "
             "skipped(manual)=%(skipped)d", summary)
    return summary


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", help="restrict to one source (fred/yfinance/soi/rbi_file)")
    ap.add_argument("--keys", nargs="+", help="restrict to specific indicator keys")
    args = ap.parse_args()

    pool = INDICATORS
    if args.only:
        pool = [i for i in pool if i.source == args.only]
    if args.keys:
        pool = [i for i in pool if i.key in args.keys]

    run(pool)


if __name__ == "__main__":
    main()
