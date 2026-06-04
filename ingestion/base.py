"""
ingestion/base.py
=================
Common machinery shared by every fetcher: a session with retries, a logger,
and the transform helpers (level / yoy / mom) so each concrete fetcher only
has to return a raw level series.
"""

import logging
import time
from typing import Optional

import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-7s  %(name)s  %(message)s",
)


def make_session(timeout: int = 30) -> requests.Session:
    """A session that retries on transient failures and sends a real UA."""
    s = requests.Session()
    retry = Retry(
        total=4, backoff_factor=1.5,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"],
    )
    s.mount("https://", HTTPAdapter(max_retries=retry))
    s.headers.update({
        "User-Agent": (
            "Mozilla/5.0 (compatible; IndiaMacroTracker/1.0; research use)"
        )
    })
    s.request = _with_timeout(s.request, timeout)  # type: ignore
    return s


def _with_timeout(func, timeout):
    def wrapper(method, url, **kwargs):
        kwargs.setdefault("timeout", timeout)
        return func(method, url, **kwargs)
    return wrapper


class BaseFetcher:
    """Subclass and implement fetch_raw() -> DataFrame[index=date, col=value]."""

    source_key: str = "base"

    def __init__(self):
        self.log = logging.getLogger(self.__class__.__name__)
        self.session = make_session()

    # --- to be implemented by subclasses ---------------------------------
    def fetch_raw(self, indicator) -> Optional[pd.DataFrame]:
        raise NotImplementedError

    # --- shared post-processing ------------------------------------------
    def apply_transform(self, indicator, df: pd.DataFrame) -> pd.DataFrame:
        if df is None or df.empty:
            return df
        df = df.sort_index()
        t = indicator.transform
        if t == "yoy":
            periods = {"M": 12, "Q": 4, "A": 1, "W": 52, "D": 252}.get(indicator.freq, 12)
            df["value"] = df["value"].pct_change(periods) * 100
        elif t == "mom":
            df["value"] = df["value"].pct_change(1) * 100
        return df.dropna(subset=["value"])

    def fetch(self, indicator) -> Optional[pd.DataFrame]:
        """Public entry point: raw pull + transform, with guardrails."""
        try:
            raw = self.fetch_raw(indicator)
            if raw is None or raw.empty:
                self.log.warning("No data returned for %s", indicator.key)
                return None
            out = self.apply_transform(indicator, raw)
            self.log.info("%s: %d rows (latest %s)",
                          indicator.key, len(out), out.index.max().date())
            return out
        except Exception as exc:  # never let one bad source kill the run
            self.log.error("FAILED %s: %s", indicator.key, exc)
            return None
        finally:
            time.sleep(0.5)  # be polite to source servers
