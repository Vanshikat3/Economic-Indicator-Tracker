"""
ingestion/rbi_fetcher.py
========================
SOURCE TYPE 3 — direct binary download (Excel / CSV) + pandas parse.

Many RBI / eaindustry / GST series are published as .xlsx or .csv files at a
stable-ish URL. The pattern is: download bytes -> read into pandas -> reshape.

IMPORTANT, READ THIS:
RBI's DBIE export URLs are session-scoped and the published Excel layouts
(merged header cells, footnote rows, "P"/"R" provisional markers) differ per
table. There is no single generic parser. So this class gives you the *download
+ parse scaffold* and a worked CSV example; for each real RBI table you wire a
small `parse_*` function keyed off indicator.key. Treat the file URLs in
config/indicators.py as placeholders until you point them at the actual export.
"""

import io

import pandas as pd

from .base import BaseFetcher


class RbiFileFetcher(BaseFetcher):
    source_key = "rbi_file"

    def fetch_raw(self, indicator):
        if not indicator.url or indicator.url.rstrip("/") == "https://www.rbi.org.in":
            self.log.warning(
                "%s has no concrete file URL yet — point indicator.url at the "
                "actual .xlsx/.csv export and add a parser.", indicator.key)
            return None

        content = self._download(indicator.url)
        if content is None:
            return None

        if indicator.url.lower().endswith((".xlsx", ".xls")):
            return self._parse_excel(indicator, content)
        if indicator.url.lower().endswith(".csv"):
            return self._parse_csv(indicator, content)

        self.log.warning("Unrecognised file type for %s", indicator.key)
        return None

    # ----------------------------------------------------------------------
    def _download(self, url) -> bytes | None:
        try:
            resp = self.session.get(url)
            resp.raise_for_status()
            return resp.content
        except Exception as exc:
            self.log.error("Download failed for %s: %s", url, exc)
            return None

    def _parse_csv(self, indicator, content: bytes) -> pd.DataFrame | None:
        # Generic two-column [date, value] CSV. Real tables need a per-key parser.
        df = pd.read_csv(io.BytesIO(content))
        return self._coerce_two_col(df)

    def _parse_excel(self, indicator, content: bytes) -> pd.DataFrame | None:
        # header=None then locate the data block; RBI sheets carry title rows.
        df = pd.read_excel(io.BytesIO(content), header=None, engine="openpyxl")
        # Heuristic: first column that parses as dates wins.
        for col in df.columns:
            dates = pd.to_datetime(df[col], errors="coerce")
            if dates.notna().sum() > 5:
                vals = pd.to_numeric(df[col + 1], errors="coerce") \
                    if (col + 1) in df.columns else None
                if vals is not None and vals.notna().sum() > 5:
                    out = pd.DataFrame({"date": dates, "value": vals}).dropna()
                    return out.set_index("date").sort_index()
        self.log.warning("Could not locate data block in Excel for %s", indicator.key)
        return None

    @staticmethod
    def _coerce_two_col(df: pd.DataFrame) -> pd.DataFrame | None:
        cols = {c.lower(): c for c in df.columns.astype(str)}
        date_col = next((cols[c] for c in cols if "date" in c or "month" in c), df.columns[0])
        val_col = next((cols[c] for c in cols if "value" in c or "rate" in c),
                       df.columns[1] if len(df.columns) > 1 else None)
        if val_col is None:
            return None
        out = pd.DataFrame({
            "date": pd.to_datetime(df[date_col], errors="coerce"),
            "value": pd.to_numeric(df[val_col], errors="coerce"),
        }).dropna()
        return out.set_index("date").sort_index()
