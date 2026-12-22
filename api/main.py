"""Read-only HTTP API over the stock data, signals and backtest results.

    uvicorn api.main:app --port 8000          # then open http://localhost:8000/docs

Serves the same Parquet extract as the dashboard (python -m app.export) and backtest/reports/*.csv, so it never
locks warehouse/dev.duckdb. Settings (environment): VN_STOCK_DASHBOARD, VN_STOCK_REPORTS (folders),
VN_STOCK_API_RATE_LIMIT (requests per minute per client, default 60; 0 turns the limit off).
"""
from __future__ import annotations

import datetime as dt
import math
import os
from enum import Enum
from typing import Annotated

import pandas as pd
from fastapi import Depends, FastAPI, Path, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from api import schemas as S
from api.ratelimit import RateLimit
from api.store import DataMissing, Store, records
from app.logic import DISCLAIMER, quality_summary
from backtest.decision import decide

DESCRIPTION = f"""
API chỉ đọc cho dữ liệu cổ phiếu sàn HOSE (khoảng 400 mã, từ 2014): giá hằng ngày, rổ VN30 theo từng thời điểm,
tín hiệu của mô hình, kết quả kiểm tra trên dữ liệu quá khứ (backtest) và độ tin cậy của dữ liệu.

**Cách đọc nhanh**
- Giá tính bằng đồng, đã điều chỉnh theo cổ tức và chia tách, để so sánh các thời điểm cho công bằng.
- Tỉ lệ viết dạng số thập phân: 0,012 nghĩa là 1,2%.
- Danh sách dài được chia trang: `page` (bắt đầu từ 1) và `page_size`; kết quả có `total` và `total_pages`.
- Lỗi luôn có dạng `{{"error": {{"code": ..., "message": ...}}}}`, kèm mã HTTP: 404 không tìm thấy, 422 tham số sai,
  429 gọi quá nhiều, 503 chưa có dữ liệu.
- Mỗi máy được gọi tối đa một số lượt mỗi phút (xem header `X-RateLimit-Remaining`).

⚠️ {DISCLAIMER}
"""

TAGS = [
    {"name": "Hệ thống", "description": "Tình trạng API và độ mới của dữ liệu."},
    {"name": "Cổ phiếu", "description": "Danh sách mã, giá hằng ngày và rổ VN30."},
    {"name": "Thị trường", "description": "Tổng quan từng phiên: VN30 tăng hay giảm, bao nhiêu mã tăng."},
    {"name": "Tín hiệu", "description": "Mã mô hình gợi ý mua ở phiên tới. " + DISCLAIMER},
    {"name": "Backtest", "description": "Nếu theo mô hình trong quá khứ thì lãi lỗ ra sao. " + DISCLAIMER},
    {"name": "Chất lượng dữ liệu", "description": "Các điểm bất thường đã phát hiện và kết quả kiểm tra tự động (dbt)."},
]

ERRORS = {404: {"model": S.Error, "description": "Không tìm thấy"}, 422: {"model": S.Error, "description": "Tham số sai"},
          429: {"model": S.Error, "description": "Gọi quá nhiều"}, 503: {"model": S.Error, "description": "Chưa có dữ liệu"}}

SYMBOL = Annotated[str, Path(description="Mã chứng khoán, ví dụ `FPT` (không phân biệt hoa thường).",
                             pattern="^[A-Za-z0-9]{2,10}$", examples=["FPT"])]
PAGE = Annotated[int, Query(ge=1, description="Số trang, bắt đầu từ 1.")]


def get_store(request: Request) -> Store:
    return request.app.state.store


Db = Annotated[Store, Depends(get_store)]


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str, details=None):
        self.status, self.code, self.message, self.details = status, code, message, details


class Config(str, Enum):
    hose = "hose"
    vn30 = "vn30"


CONFIGS = {Config.hose: "B: HOSE", Config.vn30: "A: VN30"}
CONFIG_OF_TRAINING = {"HOSE": "B: HOSE", "VN30": "A: VN30"}
RULE = ("Mua ở giá mở cửa phiên tới (bỏ nếu mở cửa sát giá trần), bán ở giá ATC hai phiên sau dù lời hay lỗ. "
        "Chốt lời và cắt lỗ theo ATR chỉ để tham khảo, chưa dùng.")


def _error(status: int, code: str, message: str, details=None) -> JSONResponse:
    return JSONResponse(status_code=status, content={"error": {"code": code, "message": message, "details": details}})


def paginate(df: pd.DataFrame, page: int, page_size: int) -> dict:
    total = len(df)
    pages = max(1, math.ceil(total / page_size))
    if page > pages and total:
        raise ApiError(404, "page_out_of_range", f"Chỉ có {pages} trang với page_size={page_size}.", {"total_pages": pages})
    chunk = df.iloc[(page - 1) * page_size: page * page_size]
    return {"items": records(chunk), "page": page, "page_size": page_size, "total": total, "total_pages": pages}


def create_app(store: Store | None = None, rate_limit: int | None = None) -> FastAPI:
    app = FastAPI(title="API chứng khoán Việt Nam (vn-stock-pipeline)", version="1.0.0", description=DESCRIPTION,
                  openapi_tags=TAGS, responses={422: ERRORS[422], 429: ERRORS[429]})
    app.state.store = store or Store()
    limit = int(os.environ.get("VN_STOCK_API_RATE_LIMIT", 60)) if rate_limit is None else rate_limit
    app.add_middleware(RateLimit, limit=limit)

    @app.exception_handler(ApiError)
    async def _api_error(request: Request, e: ApiError):
        return _error(e.status, e.code, e.message, e.details)

    @app.exception_handler(DataMissing)
    async def _missing(request: Request, e: DataMissing):
        return _error(503, "data_missing", "Chưa có dữ liệu. Chạy `dbt build`, `python -m signals.tonight` rồi "
                      "`python -m app.export` (xem signals/README.md).", {"file": e.path.name})

    @app.exception_handler(RequestValidationError)
    async def _invalid(request: Request, e: RequestValidationError):
        details = [{"where": ".".join(str(x) for x in err["loc"]), "problem": err["msg"]} for err in e.errors()]
        return _error(422, "invalid_parameter", "Tham số không hợp lệ: " + ", ".join(d["where"] for d in details) + ".",
                      details)

    @app.exception_handler(StarletteHTTPException)
    async def _http(request: Request, e: StarletteHTTPException):
        code, msg = {404: ("not_found", "Không có đường dẫn này. Xem danh sách ở /docs."),
                     405: ("method_not_allowed", "API chỉ đọc: chỉ nhận GET.")}.get(e.status_code, ("http_error", str(e.detail)))
        return _error(e.status_code, code, msg)

    def symbol_row(db: Store, symbol: str) -> pd.Series:
        sym = db.table("symbols")
        hit = sym[sym["symbol"] == symbol.upper()]
        if hit.empty:
            raise ApiError(404, "symbol_not_found", f"Không có mã {symbol.upper()} trong dữ liệu HOSE.", {"symbol": symbol.upper()})
        return hit.iloc[0]

    # --- Hệ thống -------------------------------------------------------------------------------------------------
    @app.get("/health", response_model=S.Health, tags=["Hệ thống"], summary="API còn chạy không?",
             description="Luôn trả 200 khi API chạy. `status` cho biết đã có dữ liệu chưa. Không tính vào giới hạn lượt gọi.")
    def health(db: Db):
        if not db.has_extract():
            return {"status": "no_data"}
        m = records(db.table("meta"))[0]
        return {"status": "ok", "last_session": m["last_session"], "exported_at": m["exported_at"]}

    @app.get("/v1/freshness", response_model=S.Freshness, tags=["Hệ thống"], summary="Dữ liệu mới đến đâu?",
             description="Phiên mới nhất, lúc tải giá và lúc ghi bản trích. Dữ liệu được cập nhật mỗi ngày giao dịch sau 16:00.",
             responses={503: ERRORS[503]})
    def freshness(db: Db):
        m = records(db.table("meta"))[0]
        sym = db.table("symbols")
        return {**m, "n_symbols": len(sym), "n_price_rows": len(db.table("prices"))}

    # --- Cổ phiếu ---------------------------------------------------------------------------------------------------
    @app.get("/v1/symbols", response_model=S.Page[S.Symbol], tags=["Cổ phiếu"], summary="Danh sách mã",
             description="Mọi mã có giá, xếp theo tên. Lọc theo rổ VN30 hoặc theo chữ đầu của mã.", responses={503: ERRORS[503]})
    def symbols(db: Db, page: PAGE = 1, page_size: Annotated[int, Query(ge=1, le=500, description="Số dòng mỗi trang.")] = 100,
                in_vn30: Annotated[bool | None, Query(description="`true`: chỉ mã đang thuộc VN30; `false`: chỉ mã ngoài VN30.")] = None,
                prefix: Annotated[str | None, Query(max_length=10, description="Chỉ mã bắt đầu bằng chuỗi này, ví dụ `VN`.")] = None):
        sym = db.table("symbols").sort_values("symbol")
        if in_vn30 is not None:
            sym = sym[sym["in_vn30"] == in_vn30]
        if prefix:
            sym = sym[sym["symbol"].str.startswith(prefix.upper())]
        return paginate(sym, page, page_size)

    @app.get("/v1/symbols/{symbol}", response_model=S.Symbol, tags=["Cổ phiếu"], summary="Thông tin một mã",
             responses={404: ERRORS[404], 503: ERRORS[503]})
    def symbol(db: Db, symbol: SYMBOL):
        return records(symbol_row(db, symbol).to_frame().T.infer_objects())[0]

    @app.get("/v1/prices/{symbol}", response_model=S.Page[S.Price], tags=["Cổ phiếu"], summary="Giá hằng ngày của một mã",
             description="Giá mở cửa, cao, thấp, đóng cửa, khối lượng và vài chỉ báo (MA20, MA50, RSI14). Mặc định phiên mới "
                         "nhất đứng đầu; `order=asc` để xếp từ cũ đến mới.", responses={404: ERRORS[404], 503: ERRORS[503]})
    def prices(db: Db, symbol: SYMBOL, page: PAGE = 1,
               page_size: Annotated[int, Query(ge=1, le=1000, description="Số phiên mỗi trang.")] = 100,
               start: Annotated[dt.date | None, Query(description="Từ ngày (YYYY-MM-DD), tính cả ngày này.")] = None,
               end: Annotated[dt.date | None, Query(description="Đến ngày (YYYY-MM-DD), tính cả ngày này.")] = None,
               order: Annotated[str, Query(pattern="^(asc|desc)$", description="`desc` mới nhất trước, `asc` cũ nhất trước.")] = "desc"):
        sym = symbol_row(db, symbol)["symbol"]
        if start and end and start > end:
            raise ApiError(422, "invalid_range", "`start` phải trước hoặc bằng `end`.", {"start": str(start), "end": str(end)})
        p = db.prices(sym)
        if start:
            p = p[p["trade_date"] >= pd.Timestamp(start)]
        if end:
            p = p[p["trade_date"] <= pd.Timestamp(end)]
        p = p.drop(columns="symbol")
        return paginate(p if order == "asc" else p.iloc[::-1], page, page_size)

    @app.get("/v1/vn30", response_model=S.Vn30, tags=["Cổ phiếu"], summary="Rổ VN30 vào một ngày",
             description="Các mã thuộc rổ VN30 vào ngày `date` (mặc định: phiên mới nhất). Rổ được xét lại mỗi 6 tháng; lịch "
                         "sử lấy từ thông báo của HOSE, có từ 28/07/2014.", responses={404: ERRORS[404], 503: ERRORS[503]})
    def vn30(db: Db, date: Annotated[dt.date | None, Query(description="Ngày (YYYY-MM-DD).")] = None):
        mem = db.table("vn30_membership")
        if date is None:
            date = records(db.table("meta"))[0]["last_session"]
        d = pd.Timestamp(date)
        if d < mem["valid_from"].min():
            raise ApiError(404, "before_history", f"Lịch sử rổ VN30 bắt đầu từ {mem['valid_from'].min():%d/%m/%Y}.")
        on = mem[(mem["valid_from"] <= d) & (mem["valid_to"].isna() | (d < mem["valid_to"]))].sort_values("symbol")
        return {"date": date, "n_members": len(on), "members": records(on[["symbol", "valid_from", "valid_to"]])}

    # --- Thị trường ------------------------------------------------------------------------------------------------
    @app.get("/v1/market", response_model=S.Page[S.MarketDay], tags=["Thị trường"], summary="Tổng quan từng phiên",
             description="Mỗi phiên: VN30 thay đổi bao nhiêu (chỉ số tự tính, các mã nặng như nhau), số mã tăng/giảm trên "
                         "HOSE, tổng giá trị giao dịch. Mới nhất đứng đầu.", responses={503: ERRORS[503]})
    def market(db: Db, page: PAGE = 1, page_size: Annotated[int, Query(ge=1, le=1000, description="Số phiên mỗi trang.")] = 100,
               start: Annotated[dt.date | None, Query(description="Từ ngày (YYYY-MM-DD).")] = None,
               end: Annotated[dt.date | None, Query(description="Đến ngày (YYYY-MM-DD).")] = None):
        m = db.table("market")
        if start:
            m = m[m["trade_date"] >= pd.Timestamp(start)]
        if end:
            m = m[m["trade_date"] <= pd.Timestamp(end)]
        return paginate(m.sort_values("trade_date", ascending=False), page, page_size)

    # --- Tín hiệu --------------------------------------------------------------------------------------------------
    def signal_day(db: Store, date: dt.date | None) -> dict:
        s = db.table("signals")
        if s.empty:
            raise ApiError(404, "no_signals", "Chưa có tín hiệu nào.")
        d = s["signal_date"].max() if date is None else pd.Timestamp(date)
        day = s[s["signal_date"] == d].sort_values("rank")
        if day.empty:
            have = sorted(s["signal_date"].dt.date.unique())
            raise ApiError(404, "no_signals_on_date", f"Không có tín hiệu ngày {date:%d/%m/%Y}.",
                           {"available_dates": [str(x) for x in have[-10:]]})
        first = records(day.head(1))[0]
        n_picks = int(day["is_signal"].sum())
        levels = [c for c in ("max_entry_price", "take_profit", "stop_loss", "hold_rule") if c in day.columns]
        items = day.astype({c: object for c in levels})
        items.loc[~items["is_signal"].astype(bool), levels] = None  # order levels belong to the symbols to buy only
        trained = "HOSE" if "hose" in str(first["model"]) else "VN30"
        try:
            in_use = decide(db.report("tonight_config.csv"))["model"]
        except DataMissing:
            in_use = None
        matches = None if in_use is None else in_use == CONFIG_OF_TRAINING[trained]
        notes = []
        if n_picks == 0:
            notes.append(f"Không mã nào đạt ngưỡng {first['threshold']:.0%}: không mua phiên tới. Các giá mua, chốt lời, "
                         "cắt lỗ chỉ có ở mã đạt.")
        if matches is False:
            notes.append(f"Tín hiệu ngày này do mô hình học trên {trained} tạo, khác cấu hình đang dùng ({in_use}): "
                         "thường là tín hiệu chạy trước khi đổi cấu hình; lượt chạy sau sẽ dùng cấu hình mới.")
        return {**{k: first[k] for k in ("signal_date", "model", "threshold", "threshold_method", "entry_date")},
                "exit_date": first["earliest_exit_date"], "training_set": trained, "config_in_use": in_use,
                "matches_config_in_use": matches, "rule": RULE, "n_picks": n_picks, "notes": notes,
                "disclaimer": first.get("disclaimer") or DISCLAIMER, "items": records(items)}

    @app.get("/v1/signals/latest", response_model=S.Signals, tags=["Tín hiệu"], summary="Tín hiệu mới nhất",
             description="Xác suất có lãi mô hình ước tính cho từng mã VN30, tính sau phiên mới nhất. Mã có `is_signal=true` là "
                         "mã đủ điều kiện mua ở giá mở cửa phiên tới và bán ở giá ATC hai phiên sau. Thường không có mã nào "
                         "đủ điều kiện, vì ngưỡng cao. " + DISCLAIMER, responses={404: ERRORS[404], 503: ERRORS[503]})
    def signals_latest(db: Db):
        return signal_day(db, None)

    @app.get("/v1/signals/{date}", response_model=S.Signals, tags=["Tín hiệu"], summary="Tín hiệu của một ngày",
             description="Như /v1/signals/latest nhưng cho ngày `date` (YYYY-MM-DD) trong quá khứ. " + DISCLAIMER,
             responses={404: ERRORS[404], 503: ERRORS[503]})
    def signals_on(db: Db, date: Annotated[dt.date, Path(description="Ngày tính tín hiệu (YYYY-MM-DD).")]):
        return signal_day(db, date)

    # --- Backtest --------------------------------------------------------------------------------------------------
    @app.get("/v1/backtest", response_model=S.Backtest, tags=["Backtest"], summary="Mô hình có kiếm được tiền không?",
             description="So sánh hai cách học (A trên VN30, B trên HOSE) và hai cách bán, từ 2019, chỉ mua mã thuộc rổ VN30 "
                         "vào ngày tín hiệu, đã trừ phí và thuế. `in_use` là cấu hình đang chạy hằng ngày. " + DISCLAIMER,
             responses={503: ERRORS[503]})
    def backtest(db: Db):
        r = db.report("tonight_config.csv")
        dec = decide(r)
        return {"in_use": dec["model"], "in_use_exit": "ATR (lồng)" if dec["use_atr"] else "ATC D+2",
                "disclaimer": DISCLAIMER, "items": records(r)}

    @app.get("/v1/backtest/equity", response_model=S.Equity, tags=["Backtest"], summary="Số vốn qua thời gian",
             description="Số vốn sau mỗi ngày đóng lệnh (1 = vốn ban đầu), bán ở giá ATC hai phiên sau. " + DISCLAIMER,
             responses={503: ERRORS[503]})
    def equity(db: Db, config: Annotated[Config, Query(description="`hose` (đang dùng) hoặc `vn30`.")] = Config.hose):
        e = db.report("tonight_config_equity.csv")
        col = CONFIGS[config]
        pts = e[["exit_date", col]].rename(columns={col: "equity"}).dropna()
        pts["exit_date"] = pd.to_datetime(pts["exit_date"])
        return {"config": col, "disclaimer": DISCLAIMER, "items": records(pts)}

    @app.get("/v1/backtest/yearly", response_model=S.Yearly, tags=["Backtest"], summary="Kết quả từng năm",
             description="Số lần mua bán, tỉ lệ có lãi và lãi trung bình mỗi lần, theo năm. " + DISCLAIMER,
             responses={503: ERRORS[503]})
    def yearly(db: Db, config: Annotated[Config, Query(description="`hose` (đang dùng) hoặc `vn30`.")] = Config.hose):
        y = db.report("tonight_config_yearly.csv")
        col = CONFIGS[config]
        out = pd.DataFrame({"year": y["year"].astype(int), "n_trades": y[f"{col} n"].fillna(0).astype(int),
                            "win_rate": y[f"{col} win_rate"], "avg_net_return": y[f"{col} avg_net"]})
        return {"config": col, "disclaimer": DISCLAIMER, "items": records(out)}

    # --- Chất lượng dữ liệu -------------------------------------------------------------------------------------------
    @app.get("/v1/quality", response_model=S.Quality, tags=["Chất lượng dữ liệu"], summary="Dữ liệu đáng tin đến đâu?",
             description="Số dòng giá có từng loại bất thường (các dòng được đánh dấu, không bị xoá) và kết quả lần chạy "
                         "dbt gần nhất trên dữ liệu thật.", responses={503: ERRORS[503]})
    def quality(db: Db):
        q = db.table("quality")
        total = q[q["symbol"] == "_ALL_"]
        t = total.iloc[0] if len(total) else None
        n_rows = int(t["n_rows"]) if t is not None else int(q["n_rows"].sum())
        try:
            dbt_res = db.table("dbt_results")
        except DataMissing:
            dbt_res = pd.DataFrame(columns=["kind", "status", "n", "generated_at"])
        gen = records(dbt_res.head(1))[0]["generated_at"] if len(dbt_res) else None
        return {"n_rows": n_rows, "share_clean": None if t is None else float(t["share_clean"]),
                "issues": records(quality_summary(q)), "dbt_generated_at": gen,
                "dbt": records(dbt_res[["kind", "status", "n"]])}

    @app.get("/v1/quality/{symbol}", response_model=S.SymbolQuality, tags=["Chất lượng dữ liệu"],
             summary="Bất thường dữ liệu của một mã", responses={404: ERRORS[404], 503: ERRORS[503]})
    def quality_symbol(db: Db, symbol: SYMBOL):
        sym = symbol_row(db, symbol)["symbol"]
        q = db.table("quality")
        return records(q[q["symbol"] == sym])[0]

    return app


app = create_app()
