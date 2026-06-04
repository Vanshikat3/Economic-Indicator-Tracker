"""
ingestion/soi_fetcher.py
========================
SOURCE TYPE 2 — HTML scrape with BeautifulSoup (+ fixed-width text fallback).

The NCEI ENSO page renders a monthly SOI table. Government pages frequently
flip between an HTML <table> and a plain fixed-width text dump, so this fetcher
tries pandas.read_html first (the robust path for tabular HTML), then falls
back to parsing the CPC fixed-width standardized-SOI file.

This is the realistic shape of "scraping": defensive, multi-strategy, and
verbose when something shifts under you.
"""

import io
import re

import pandas as pd
from bs4 import BeautifulSoup

from .base import BaseFetcher

CPC_SOI_TXT = "https://www.cpc.ncep.noaa.gov/data/indices/soi"
MONTHS = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN",
          "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]


class SoiFetcher(BaseFetcher):
    source_key = "soi"

    def fetch_raw(self, indicator):
        # --- strategy A: tabular HTML via BeautifulSoup + read_html --------
        df = self._try_html(indicator.url)
        if df is not None and not df.empty:
            self.log.info("SOI parsed via HTML table")
            return df

        # --- strategy B: CPC fixed-width standardized SOI text -------------
        self.log.info("HTML parse empty; falling back to CPC fixed-width text")
        return self._try_fixed_width()

    # ----------------------------------------------------------------------
    def _try_html(self, url):
        try:
            resp = self.session.get(url)
            resp.raise_for_status()
        except Exception as exc:
            self.log.warning("SOI HTML fetch failed: %s", exc)
            return None

        soup = BeautifulSoup(resp.text, "lxml")
        tables = soup.find_all("table")
        for tbl in tables:
            try:
                frame = pd.read_html(io.StringIO(str(tbl)))[0]
            except ValueError:
                continue
            cols = [str(c).upper() for c in frame.columns]
            if "YEAR" in cols and any(m in cols for m in MONTHS):
                return self._wide_to_long(frame)
        return None

    def _try_fixed_width(self):
        resp = self.session.get(CPC_SOI_TXT)
        resp.raise_for_status()
        # The standardized block starts after a "STANDARDIZED" header line.
        text = resp.text
        idx = text.upper().rfind("STANDARDIZED")
        block = text[idx:] if idx != -1 else text

        records = []
        for line in block.splitlines():
            parts = line.split()
            if len(parts) == 13 and re.fullmatch(r"\d{4}", parts[0]):
                year = int(parts[0])
                for m, raw in enumerate(parts[1:], start=1):
                    try:
                        val = float(raw)
                    except ValueError:
                        continue
                    if val <= -99:           # missing-data sentinel
                        continue
                    records.append((pd.Timestamp(year=year, month=m, day=1), val))
        if not records:
            return None
        df = pd.DataFrame(records, columns=["date", "value"]).set_index("date")
        return df

    @staticmethod
    def _wide_to_long(frame: pd.DataFrame) -> pd.DataFrame:
        frame.columns = [str(c).upper() for c in frame.columns]
        long = frame.melt(id_vars="YEAR", value_vars=MONTHS,
                          var_name="month", value_name="value")
        long["value"] = pd.to_numeric(long["value"], errors="coerce")
        long = long.dropna(subset=["value"])
        long = long[long["value"] > -99]
        long["date"] = pd.to_datetime(
            long["YEAR"].astype(str) + long["month"], format="%Y%b")
        return long[["date", "value"]].set_index("date").sort_index()
