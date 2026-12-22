import pytest
import requests

from ingest.http import USER_AGENT, PoliteSession


class FakeClock:
    def __init__(self):
        self.t = 100.0
        self.slept = []

    def clock(self):
        return self.t

    def sleep(self, s):
        self.slept.append(s)
        self.t += s


class FakeResp:
    def __init__(self, code):
        self.status_code = code

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}", response=self)


class FakeSession:
    def __init__(self, codes):
        self.codes = list(codes)
        self.headers = {}
        self.calls = 0

    def request(self, method, url, timeout, **kw):
        self.calls += 1
        c = self.codes.pop(0)
        if c == "timeout":
            raise requests.Timeout("slow")
        return FakeResp(c)


def make(codes, **kw):
    fc = FakeClock()
    fs = FakeSession(codes)
    return PoliteSession(session=fs, sleep=fc.sleep, clock=fc.clock, **kw), fs, fc


def test_user_agent_is_honest():
    ps, fs, _ = make([200])
    assert fs.headers["User-Agent"] == USER_AGENT and "vn-stock-pipeline" in USER_AGENT


def test_min_interval_between_calls():
    ps, fs, fc = make([200, 200, 200], min_interval=3.0)
    ps.get("u")
    fc.t += 1.0          # 1 s of work between calls
    ps.get("u")
    ps.get("u")
    assert fc.slept == [2.0, 3.0]


def test_retries_on_timeout_and_5xx_then_succeeds():
    ps, fs, fc = make(["timeout", 503, 200], min_interval=0)
    assert ps.get("u").status_code == 200
    assert fs.calls == 3


def test_gives_up_after_retries():
    ps, fs, _ = make([500, 500, 500], min_interval=0)
    with pytest.raises(requests.HTTPError):
        ps.get("u")
    assert fs.calls == 3


def test_4xx_not_retried_but_429_is():
    ps, fs, _ = make([404], min_interval=0)
    with pytest.raises(requests.HTTPError):
        ps.get("u")
    assert fs.calls == 1
    ps, fs, _ = make([429, 200], min_interval=0)
    assert ps.get("u").status_code == 200 and fs.calls == 2
