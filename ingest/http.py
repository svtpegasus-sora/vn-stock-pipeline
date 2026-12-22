"""Polite HTTP session shared by all downloaders: min interval between calls, retries, honest User-Agent."""
from __future__ import annotations

import os
import time
from pathlib import Path
from typing import Callable

import requests

DATA_ROOT = Path(os.environ.get("VN_STOCK_DATA", r"D:\Projects\Stock\data"))
USER_AGENT = "vn-stock-pipeline/0.1 (personal research project; daily prices, low rate)"


class PoliteSession:
    def __init__(self, min_interval: float = 3.0, retries: int = 3, timeout: float = 30.0,
                 session: requests.Session | None = None,
                 sleep: Callable[[float], None] = time.sleep, clock: Callable[[], float] = time.monotonic):
        self.min_interval, self.retries, self.timeout = min_interval, retries, timeout
        self.s = session or requests.Session()
        self.s.headers["User-Agent"] = USER_AGENT
        self.sleep, self.clock = sleep, clock
        self._last = None

    def wait(self) -> None:
        """Block until at least min_interval has passed since the previous call."""
        if self._last is not None:
            gap = self.min_interval - (self.clock() - self._last)
            if gap > 0:
                self.sleep(gap)
        self._last = self.clock()

    def request(self, method: str, url: str, **kw) -> requests.Response:
        for attempt in range(1, self.retries + 1):
            self.wait()
            try:
                r = self.s.request(method, url, timeout=self.timeout, **kw)
                if r.status_code == 429 or r.status_code >= 500:
                    raise requests.HTTPError(f"HTTP {r.status_code}", response=r)
                r.raise_for_status()
                return r
            except (requests.ConnectionError, requests.Timeout, requests.HTTPError) as e:
                resp = getattr(e, "response", None)
                if resp is not None and 400 <= resp.status_code < 500 and resp.status_code != 429:
                    raise
                if attempt == self.retries:
                    raise
                self.sleep(5 * 2 ** attempt)
        raise AssertionError("unreachable")

    def get(self, url: str, **kw) -> requests.Response:
        return self.request("GET", url, **kw)

    def post(self, url: str, **kw) -> requests.Response:
        return self.request("POST", url, **kw)
