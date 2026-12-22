"""VN30 basket as of 2026-12-22 (from trading.vietcap.com.vn getByGroup?group=VN30; raw response in
data/raw/_responses/vietcap_vn30/). HOSE reviews the basket in January and July.

Survivorship bias: history since 2015 is loaded for TODAY's members only. Stocks that left the basket (or were
delisted) are missing, so any backtest on this universe is biased upward. See docs/data-sources.md."""

VN30_AS_OF = "2026-12-22"
VN30 = ("ACB BID BSR CTG FPT GAS GVR HDB HPG LPB MBB MCH MSN MWG SAB "
        "SHB SSB SSI STB TCB TCX VCB VHM VIB VIC VJC VNM VPB VPL VRE").split()
