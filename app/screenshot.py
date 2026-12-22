"""Retake the README screenshot (docs/img/demo.png) from a running app, with the Edge or Chrome already installed.

    streamlit run app/streamlit_app.py --server.headless true --server.port 8599
    python -m app.screenshot [URL] [--channel msedge|chrome]

Needs the dev dependency `playwright` (no browser download: it drives the installed Edge/Chrome)."""
from __future__ import annotations

import sys
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "docs" / "img" / "demo.png"


def main(argv):
    from playwright.sync_api import sync_playwright

    url = next((a for a in argv if a.startswith("http")), "http://127.0.0.1:8599/")
    channel = argv[argv.index("--channel") + 1] if "--channel" in argv else "msedge"
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch(channel=channel, headless=True)
        pg = b.new_page(viewport={"width": 1400, "height": 1150}, device_scale_factor=2)
        pg.goto(url, wait_until="networkidle")
        pg.wait_for_function("document.querySelectorAll('[data-testid=\"stMetric\"]').length >= 4", timeout=60000)
        pg.wait_for_selector("canvas, svg.marks", timeout=60000)
        pg.wait_for_timeout(3000)   # let the charts finish drawing
        pg.screenshot(path=str(OUT), full_page=True)
        b.close()
    print(OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
