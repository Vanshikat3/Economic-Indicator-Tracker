"""
ingestion/fred_fetcher.py
=========================
SOURCE TYPE 1 — clean REST API.

FRED (St. Louis Fed) is the gold standard: free, JSON, one stable endpoint.
Get a free key at https://fredapi.stlouisfed.org/ and export it:

    export FRED_API_KEY=your_key_here

Handles US CPI, US/India 10Y yields, unemployment, India CPI (OECD mirror), etc.
"""

import os

import pandas as pd

from .base import BaseFetcher

FRED_ENDPOINT = "https://api.stlouisfed.org/fred/series/observations"


class FredFetcher(BaseFetcher):
    source_key = "fred"

    def __init__(self):
        super().__init__()
        self.api_key = os.environ.get("FRED_API_KEY")
        if not self.api_key:
            self.log.warning(
                "FRED_API_KEY not set — FRED indicators will be skipped."
            )

    def fetch_raw(self, indicator):
        if not self.api_key:
            return None

        params = {
            "series_id": indicator.series_id,
            "api_key": self.api_key,
            "file_type": "json",
            "observation_start": "2015-01-01",
        }
        resp = self.session.get(FRED_ENDPOINT, params=params)
        resp.raise_for_status()
        obs = resp.json().get("observations", [])
        if not obs:
            return None

        df = pd.DataFrame(obs)[["date", "value"]]
        df["date"] = pd.to_datetime(df["date"])
        # FRED uses "." for missing observations
        df["value"] = pd.to_numeric(df["value"], errors="coerce")
        return df.dropna(subset=["value"]).set_index("date")
