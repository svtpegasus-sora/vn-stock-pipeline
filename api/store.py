"""Read-only access to the dashboard extract (warehouse/dashboard/*.parquet) and the backtest reports (CSV).

The API never opens warehouse/dev.duckdb, so it can run during the 16:00 build. Files are re-read when their
modification time changes (python -m app.export replaces them atomically), otherwise served from memory.
"""
from __future__ import annotations

import os
import threading
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DASHBOARD = Path(os.environ.get("VN_STOCK_DASHBOARD", ROOT / "warehouse" / "dashboard"))
REPORTS = Path(os.environ.get("VN_STOCK_REPORTS", ROOT / "backtest" / "reports"))


class DataMissing(Exception):
    """A file of the extract or a report is not there (export not run yet)."""

    def __init__(self, path: Path):
        super().__init__(str(path))
        self.path = path


class Store:
    def __init__(self, dashboard: Path = DASHBOARD, reports: Path = REPORTS):
        self.dashboard, self.reports = Path(dashboard), Path(reports)
        self._cache: dict[Path, tuple[float, pd.DataFrame]] = {}
        self._lock = threading.Lock()

    def _load(self, path: Path, reader) -> pd.DataFrame:
        try:
            mtime = path.stat().st_mtime
        except FileNotFoundError:
            raise DataMissing(path) from None
        with self._lock:
            hit = self._cache.get(path)
            if hit and hit[0] == mtime:
                return hit[1]
        df = reader(path)
        with self._lock:
            self._cache[path] = (mtime, df)
        return df

    def table(self, name: str) -> pd.DataFrame:
        """One table of the extract, e.g. 'prices'. Prices come sorted by symbol and date."""
        def read(p):
            df = pd.read_parquet(p)
            if name == "prices":
                df = df.sort_values(["symbol", "trade_date"], ignore_index=True)
            return df
        return self._load(self.dashboard / f"{name}.parquet", read)

    def prices(self, symbol: str) -> pd.DataFrame:
        """One symbol's rows, oldest first: a slice through a symbol -> (start, stop) index built once per file version."""
        p = self.table("prices")
        with self._lock:
            idx = self._index if getattr(self, "_index_of", None) is p else None
        if idx is None:
            codes = p["symbol"].to_numpy()
            starts = p.index[p["symbol"].ne(p["symbol"].shift())].tolist()
            idx = {codes[a]: (a, b) for a, b in zip(starts, starts[1:] + [len(p)])}
            with self._lock:
                self._index, self._index_of = idx, p
        a, b = idx.get(symbol, (0, 0))
        return p.iloc[a:b]

    def report(self, name: str) -> pd.DataFrame:
        return self._load(self.reports / name, pd.read_csv)

    def has_extract(self) -> bool:
        return (self.dashboard / "meta.parquet").exists()


def records(df: pd.DataFrame) -> list[dict]:
    """Rows as plain dicts: dates as date, timestamps as datetime, NaN/NaT as None."""
    out = df.copy()
    for c in out.columns:
        s = out[c]
        if pd.api.types.is_datetime64_any_dtype(s):
            if getattr(s.dt, "tz", None) is None and (s.dropna() == s.dropna().dt.normalize()).all():
                out[c] = s.dt.date
            else:
                out[c] = s.dt.to_pydatetime()
    out = out.astype(object).where(out.notna(), None)
    return out.to_dict("records")
