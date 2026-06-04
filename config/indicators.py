"""
config/indicators.py
====================
Single source of truth for the entire data universe.

Each indicator is declared once, as metadata. The fetchers read this registry
to know *what* and *how* to pull; the Streamlit app reads it to know *what* and
*how* to display. Adding a 41st indicator = adding one Indicator() line here,
nothing else.

`source` decides which fetcher handles it:
    "fred"     -> ingestion/fred_fetcher.py      (clean REST API)
    "yfinance" -> ingestion/yfinance_fetcher.py  (markets / derived ratios)
    "soi"      -> ingestion/soi_fetcher.py       (NOAA scrape)
    "rbi_file" -> ingestion/rbi_fetcher.py       (direct Excel/CSV download)
    "manual"   -> not auto-fetched yet; needs a bespoke scraper or CSV drop
                  into data/raw/  (MOSPI, eaindustry, FADA, PPAC, etc.)
"""

from dataclasses import dataclass, field
from typing import Optional


# ---- categories (drive the dashboard tabs) --------------------------------
CATEGORIES = [
    "Inflation & Prices",
    "Growth & Production",
    "Central Bank & Rates",
    "Liquidity & Reserves",
    "High-Frequency",
    "External Trade & Flows",
    "Climate",
]


@dataclass(frozen=True)
class Indicator:
    key: str                      # unique slug, also the DB series id
    name: str                     # display name
    category: str                 # must be one of CATEGORIES
    source: str                   # fetcher router key (see module docstring)
    series_id: Optional[str] = None   # source-specific id (FRED code, ticker, …)
    url: Optional[str] = None         # download / scrape URL when applicable
    unit: str = ""                # "%", "₹ L Cr", "USD Mn", "index", …
    freq: str = "M"               # D / W / M / Q / A
    transform: str = "level"      # "level" | "yoy" | "mom" | "ratio"
    notes: str = ""


# ---------------------------------------------------------------------------
# THE DATA UNIVERSE
# ---------------------------------------------------------------------------
INDICATORS: list[Indicator] = [

    # 1. INFLATION & PRICES ------------------------------------------------
    Indicator("us_cpi", "US CPI (Headline)", "Inflation & Prices", "fred",
              series_id="CPIAUCSL", unit="% YoY", freq="M", transform="yoy"),
    Indicator("us_core_cpi", "US Core CPI", "Inflation & Prices", "fred",
              series_id="CPILFESL", unit="% YoY", freq="M", transform="yoy"),
    Indicator("us_unemployment", "US Unemployment Rate", "Inflation & Prices", "fred",
              series_id="UNRATE", unit="%", freq="M"),
    Indicator("in_cpi", "India CPI (Headline)", "Inflation & Prices", "fred",
              series_id="INDCPIALLMINMEI", unit="% YoY", freq="M", transform="yoy",
              notes="OECD-sourced via FRED; MOSPI is the primary release."),
    Indicator("in_wpi", "India WPI (All Commodities)", "Inflation & Prices", "manual",
              url="https://eaindustry.nic.in/", unit="% YoY", freq="M",
              notes="Office of Economic Adviser; Excel publication, bespoke parse."),
    Indicator("in_core_cpi", "India Core CPI", "Inflation & Prices", "manual",
              unit="% YoY", freq="M", notes="Derived from MOSPI sub-indices."),

    # 2. GROWTH & PRODUCTION ----------------------------------------------
    Indicator("in_gdp", "India Real GDP", "Growth & Production", "fred",
              series_id="NGDPRSAXDCINQ", unit="% YoY", freq="Q", transform="yoy",
              notes="Cross-check against MOSPI base 2022-23."),
    Indicator("in_iip", "India IIP", "Growth & Production", "manual",
              url="https://eaindustry.nic.in/", unit="% YoY", freq="M"),
    Indicator("in_pmi_mfg", "India Manufacturing PMI", "Growth & Production", "manual",
              url="https://www.pmi.spglobal.com/", unit="index", freq="M",
              notes="S&P Global press release; licensed data."),
    Indicator("in_pmi_svc", "India Services PMI", "Growth & Production", "manual",
              unit="index", freq="M"),
    Indicator("in_gva", "India GVA", "Growth & Production", "manual",
              unit="% YoY", freq="Q"),
    Indicator("in_gni", "India GNI", "Growth & Production", "manual",
              unit="% YoY", freq="A"),
    Indicator("in_gndi", "India GNDI", "Growth & Production", "manual",
              unit="% YoY", freq="A"),
    Indicator("in_ndp", "India NDP", "Growth & Production", "manual",
              unit="% YoY", freq="A"),

    # 3. CENTRAL BANK & RATES ---------------------------------------------
    Indicator("rbi_repo", "RBI Repo Rate", "Central Bank & Rates", "rbi_file",
              url="https://www.rbi.org.in/", unit="%", freq="D"),
    Indicator("rbi_reverse_repo", "RBI Reverse Repo (SDF era)", "Central Bank & Rates",
              "rbi_file", unit="%", freq="D"),
    Indicator("rbi_msf", "RBI MSF Rate", "Central Bank & Rates", "rbi_file",
              unit="%", freq="D"),
    Indicator("rbi_sdf", "RBI SDF Rate", "Central Bank & Rates", "rbi_file",
              unit="%", freq="D"),
    Indicator("in_10y", "India 10Y G-Sec Yield", "Central Bank & Rates", "fred",
              series_id="IRLTLT01INM156N", unit="%", freq="M"),
    Indicator("us_10y", "US 10Y Treasury Yield", "Central Bank & Rates", "fred",
              series_id="DGS10", unit="%", freq="D"),
    Indicator("in_mclr", "India 1Y MCLR (median)", "Central Bank & Rates", "manual",
              url="https://www.rbi.org.in/", unit="%", freq="M"),

    # 4. LIQUIDITY & RESERVES ---------------------------------------------
    Indicator("forex_total", "Forex Reserves (Total)", "Liquidity & Reserves", "rbi_file",
              url="https://www.rbi.org.in/", unit="USD Mn", freq="W"),
    Indicator("forex_fca", "Foreign Currency Assets", "Liquidity & Reserves", "rbi_file",
              unit="USD Mn", freq="W"),
    Indicator("forex_gold", "Gold Reserves", "Liquidity & Reserves", "rbi_file",
              unit="USD Mn", freq="W"),
    Indicator("forex_sdr", "SDRs", "Liquidity & Reserves", "rbi_file",
              unit="USD Mn", freq="W"),
    Indicator("forex_rt", "Reserve Tranche Position", "Liquidity & Reserves", "rbi_file",
              unit="USD Mn", freq="W"),

    # 5. HIGH-FREQUENCY ----------------------------------------------------
    Indicator("eway_bills", "E-Way Bills", "High-Frequency", "manual",
              url="https://www.gst.gov.in/download/gststatistics", unit="% YoY", freq="M"),
    Indicator("digital_payments", "Retail/Digital Payments (UPI value)", "High-Frequency",
              "manual", url="https://www.rbi.org.in/", unit="% YoY", freq="M"),
    Indicator("rural_wages", "Rural Wages", "High-Frequency", "manual",
              unit="% YoY", freq="M"),
    Indicator("pv_sales", "Passenger Vehicle Sales", "High-Frequency", "manual",
              url="https://www.fada.in/", unit="% YoY", freq="M"),
    Indicator("pol_consumption", "POL (Petroleum) Consumption", "High-Frequency", "manual",
              url="https://www.ppac.gov.in/", unit="% YoY", freq="M"),
    Indicator("credit_industry", "Credit to Industry", "High-Frequency", "rbi_file",
              unit="% YoY", freq="M"),
    Indicator("cement_prod", "Cement Production", "High-Frequency", "manual",
              unit="% YoY", freq="M"),
    Indicator("coal_prod", "Coal Production", "High-Frequency", "manual",
              unit="% YoY", freq="M"),
    Indicator("steel_prod", "Steel Production", "High-Frequency", "manual",
              unit="% YoY", freq="M"),
    Indicator("air_traffic", "Domestic Air Passenger Traffic", "High-Frequency", "manual",
              url="https://www.dgca.gov.in/", unit="% YoY", freq="M"),

    # 6. EXTERNAL TRADE & FLOWS -------------------------------------------
    Indicator("trade_balance", "Merchandise Trade Balance", "External Trade & Flows",
              "manual", url="https://tradestat.commerce.gov.in/", unit="USD Mn", freq="M"),
    Indicator("fdi_net", "Net FDI Flows", "External Trade & Flows", "manual",
              url="https://dpiit.gov.in/", unit="USD Mn", freq="Q"),
    Indicator("fii_net", "Net FII/FPI Flows", "External Trade & Flows", "manual",
              url="https://www.fpi.nsdl.co.in/", unit="USD Mn", freq="M"),
    Indicator("usdinr", "USD/INR", "External Trade & Flows", "yfinance",
              series_id="INR=X", unit="₹", freq="D"),
    Indicator("dxy", "Dollar Index (DXY)", "External Trade & Flows", "yfinance",
              series_id="DX-Y.NYB", unit="index", freq="D"),
    Indicator("copper_gold", "Copper/Gold Ratio", "External Trade & Flows", "yfinance",
              series_id="HG=F|GC=F", unit="ratio", freq="D", transform="ratio",
              notes="Risk-appetite gauge: copper front-month / gold front-month."),
    Indicator("mcap_gdp", "Market Cap to GDP (Buffett)", "External Trade & Flows", "manual",
              unit="%", freq="M", notes="NSE+BSE mcap / nominal GDP; derived."),

    # 7. CLIMATE -----------------------------------------------------------
    Indicator("soi", "Southern Oscillation Index", "Climate", "soi",
              url="https://www.ncei.noaa.gov/access/monitoring/enso/soi",
              unit="index", freq="M",
              notes="Negative = El Nino (deficient monsoon risk); positive = La Nina."),
]


# ---- convenience accessors -------------------------------------------------
def by_category(category: str) -> list[Indicator]:
    return [i for i in INDICATORS if i.category == category]


def by_source(source: str) -> list[Indicator]:
    return [i for i in INDICATORS if i.source == source]


def get(key: str) -> Indicator:
    return next(i for i in INDICATORS if i.key == key)


if __name__ == "__main__":
    print(f"Total indicators: {len(INDICATORS)}")
    for cat in CATEGORIES:
        print(f"  {cat}: {len(by_category(cat))}")
    print("\nBy source:")
    for src in {"fred", "yfinance", "soi", "rbi_file", "manual"}:
        print(f"  {src}: {len(by_source(src))}")
