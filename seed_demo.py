"""
seed_demo.py
============
Optional: populate the DB with synthetic-but-plausible data so you can see the
dashboard render before wiring up FRED keys / scrapers.

    python seed_demo.py

Delete data/macro.db afterwards (or run the real runner) to clear it.
"""

import numpy as np
import pandas as pd

from config.indicators import INDICATORS
from storage import db

rng = np.random.default_rng(7)
idx = pd.date_range("2021-01-31", periods=60, freq="ME")

for ind in INDICATORS:
    base = {"%": 5, "% YoY": 4, "₹": 88, "index": 55,
            "USD Mn": 600000, "ratio": 0.18}.get(ind.unit.strip(), 100)
    walk = base + np.cumsum(rng.normal(0, base * 0.01, len(idx)))
    db.upsert(ind.key, pd.DataFrame({"value": walk}, index=idx))

print(f"Seeded {len(INDICATORS)} demo series.")
print(db.coverage().head().to_string(index=False))
