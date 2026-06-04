"""
ingestion/yfinance_fetcher.py
=============================
SOURCE TYPE 4 (bonus) — markets via yfinance.

USD/INR, DXY, and any derived ratio (copper/gold) where the "series_id" holds
two tickers joined by "|". Daily data, resampled to month-end so it lines up
with the macro series on shared charts.
"""

import pandas as pd
import yfinance as yf

from .base import BaseFetcher


class YFinanceFetcher(BaseFetcher):
    source_key = "yfinance"

    def fetch_raw(self, indicator):
        if "|" in (indicator.series_id or ""):
            return self._ratio(indicator.series_id)
        return self._single(indicator.series_id)

    def _single(self, ticker: str) -> pd.DataFrame | None:
        hist = yf.Ticker(ticker).history(period="5y", interval="1d")
        if hist.empty:
            return None
        s = hist["Close"].rename("value")
        s.index = s.index.tz_localize(None)
        return s.to_frame()

    def _ratio(self, pair: str) -> pd.DataFrame | None:
        num_t, den_t = pair.split("|")
        num = self._single(num_t)
        den = self._single(den_t)
        if num is None or den is None:
            return None
        joined = num.join(den, lsuffix="_n", rsuffix="_d", how="inner")
        joined["value"] = joined["value_n"] / joined["value_d"]
        return joined[["value"]]
