"""Self-contained HTML backtest report: backtest/reports/index.html (no external files or libraries).

    python -m backtest.report_html

Equity curves (log scale, hover crosshair), strategy comparison, yearly returns, fee sensitivity and the
hold-or-cut table. Results come from past data and are not investment advice.
"""
from __future__ import annotations

import datetime as dt
import html
import json

import pandas as pd

from backtest import engine as E
from backtest.compare import REPORTS, run_all, yearly_returns
from backtest.data import connect, load_calendar, load_prices
from backtest.run_rules import DISCLAIMER

CHART = {  # strategy -> label shown in the chart (categorical slots 1-4, fixed order)
    "hgb nested threshold top3": "HGB ngưỡng lồng",
    "hgb p>=0.55 top3": "HGB p ≥ 0,55 (cố định)",
    "rule ma5_over_ma20_trend": "Luật MA5 cắt MA20",
    "benchmark_every_session": "Mua mọi phiên (mốc)",
}
PCT_COLS = {"win_rate", "avg_net_return", "median_net_return", "avg_gross_return", "max_drawdown", "cagr"}

CSS = """
.viz-root{color-scheme:light;--surface-1:#fff;--text-primary:#191919;--text-secondary:#666;--grid:#e6e6e6;
--series-1:#257de0;--series-2:#f47230;--series-3:#00b894;--series-4:#f2a600}
@media (prefers-color-scheme:dark){:root:where(:not([data-theme="light"])) .viz-root{color-scheme:dark;
--surface-1:#191919;--text-primary:#efefef;--text-secondary:#9c9c9c;--grid:#2e2e2e;
--series-1:#338ced;--series-2:#e76624;--series-3:#00a888;--series-4:#d28e05}}
:root[data-theme="dark"] .viz-root{color-scheme:dark;--surface-1:#191919;--text-primary:#efefef;
--text-secondary:#9c9c9c;--grid:#2e2e2e;--series-1:#338ced;--series-2:#e76624;--series-3:#00a888;--series-4:#d28e05}
body{margin:0}
.viz-root{background:var(--surface-1);color:var(--text-primary);font:14px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif;
padding:24px;max-width:1100px;margin:0 auto;min-height:100vh;box-sizing:border-box}
h1{font-size:22px;margin:0 0 4px}h2{font-size:17px;margin:32px 0 8px}
.sub,.note{color:var(--text-secondary)}.disc{border-left:3px solid var(--text-secondary);padding:6px 12px;margin:12px 0;
color:var(--text-secondary)}
table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums;font-size:13px}
th,td{padding:4px 8px;border-bottom:1px solid var(--grid);text-align:right;white-space:nowrap}
th:first-child,td:first-child{text-align:left}th{color:var(--text-secondary);font-weight:600}
.tablewrap{overflow-x:auto}
.legend{display:flex;gap:16px;flex-wrap:wrap;margin:8px 0;color:var(--text-primary)}
.legend span{display:inline-flex;align-items:center;gap:6px}
.key{width:16px;height:2px;border-radius:1px;display:inline-block}
#chart{position:relative}#chart svg{display:block;width:100%;height:auto;overflow:visible}
.axis text{fill:var(--text-secondary);font-size:11px}.grid line{stroke:var(--grid);stroke-width:1}
.tip{position:absolute;pointer-events:none;background:var(--surface-1);border:1px solid var(--grid);border-radius:6px;
padding:6px 8px;font-size:12px;display:none;box-shadow:0 2px 8px rgba(0,0,0,.15);white-space:nowrap}
.tip .row{display:flex;align-items:center;gap:6px}.tip b{margin-left:auto;padding-left:12px;font-variant-numeric:tabular-nums}
"""

JS = r"""
(function(){
const D = JSON.parse(document.getElementById('eqdata').textContent);
const W=1000,H=380,m={l:48,r:150,t:12,b:28};
const svgNS='http://www.w3.org/2000/svg';
const NF2={minimumFractionDigits:2,maximumFractionDigits:2},NF3={minimumFractionDigits:3,maximumFractionDigits:3};
const el=(n,a)=>{const e=document.createElementNS(svgNS,n);for(const k in a)e.setAttribute(k,a[k]);return e;};
const xs=D.dates.map(d=>Date.parse(d));
const x0=xs[0],x1=xs[xs.length-1];
let lo=Infinity,hi=-Infinity;D.series.forEach(s=>s.values.forEach(v=>{if(v!=null){lo=Math.min(lo,v);hi=Math.max(hi,v);}}));
lo=Math.min(lo,1);hi=Math.max(hi,1);
const ly0=Math.log(lo*0.9),ly1=Math.log(hi*1.1);
const X=t=>m.l+(t-x0)/(x1-x0)*(W-m.l-m.r);
const Y=v=>m.t+(ly1-Math.log(v))/(ly1-ly0)*(H-m.t-m.b);
const svg=el('svg',{viewBox:`0 0 ${W} ${H}`,role:'img','aria-label':'Đường vốn theo chiến lược, thang log'});
const g=el('g',{class:'grid'}),ax=el('g',{class:'axis'});
[0.1,0.125,0.25,0.5,1,1.5,2,3,4].filter(v=>v>=lo*0.9&&v<=hi*1.1).forEach(v=>{
  g.appendChild(el('line',{x1:m.l,x2:W-m.r,y1:Y(v),y2:Y(v)}));
  const t=el('text',{x:m.l-6,y:Y(v)+4,'text-anchor':'end'});t.textContent=v.toLocaleString('vi-VN');ax.appendChild(t);});
const y0=new Date(x0).getFullYear(),y1=new Date(x1).getFullYear();
for(let y=y0+1;y<=y1;y++){const t=el('text',{x:X(Date.UTC(y,0,1)),y:H-8,'text-anchor':'middle'});t.textContent=y;ax.appendChild(t);}
svg.appendChild(g);svg.appendChild(ax);
const ends=[];
D.series.forEach((s,i)=>{
  let d='';s.values.forEach((v,j)=>{if(v==null)return;d+=(d?'L':'M')+X(xs[j]).toFixed(1)+','+Y(v).toFixed(1);});
  svg.appendChild(el('path',{d,fill:'none',stroke:`var(--series-${i+1})`,'stroke-width':2,'stroke-linejoin':'round','stroke-linecap':'round'}));
  let k=s.values.length-1;while(s.values[k]==null)k--;ends.push({i,y:Y(s.values[k]),x:X(xs[k]),v:s.values[k],name:s.name});
});
ends.sort((a,b)=>a.y-b.y);for(let k=1;k<ends.length;k++)if(ends[k].y-ends[k-1].y<14)ends[k].y=ends[k-1].y+14;
ends.forEach(e=>{svg.appendChild(el('circle',{cx:e.x,cy:e.y,r:4,fill:`var(--series-${e.i+1})`,stroke:'var(--surface-1)','stroke-width':2}));
  const t=el('text',{x:e.x+8,y:e.y+4,fill:'var(--text-primary)','font-size':12});
  t.textContent=e.name+' '+e.v.toLocaleString('vi-VN',NF2);svg.appendChild(t);});
const ch=el('line',{y1:m.t,y2:H-m.b,stroke:'var(--text-secondary)','stroke-width':1,visibility:'hidden'});svg.appendChild(ch);
const hit=el('rect',{x:m.l,y:m.t,width:W-m.l-m.r,height:H-m.t-m.b,fill:'transparent'});svg.appendChild(hit);
const box=document.getElementById('chart');box.appendChild(svg);
const tip=document.createElement('div');tip.className='tip';box.appendChild(tip);
function show(ev){
  const r=svg.getBoundingClientRect(),px=(ev.clientX-r.left)*W/r.width;
  const t=x0+(px-m.l)/(W-m.l-m.r)*(x1-x0);let j=0,best=Infinity;
  for(let k=0;k<xs.length;k++){const dd=Math.abs(xs[k]-t);if(dd<best){best=dd;j=k;}}
  ch.setAttribute('x1',X(xs[j]));ch.setAttribute('x2',X(xs[j]));ch.setAttribute('visibility','visible');
  tip.replaceChildren();const h=document.createElement('div');h.textContent=new Date(xs[j]).toLocaleDateString('vi-VN');tip.appendChild(h);
  D.series.forEach((s,i)=>{if(s.values[j]==null)return;const row=document.createElement('div');row.className='row';
    const k=document.createElement('span');k.className='key';k.style.background=`var(--series-${i+1})`;
    const n=document.createElement('span');n.textContent=s.name;
    const b=document.createElement('b');b.textContent=s.values[j].toLocaleString('vi-VN',NF3);
    row.append(k,n,b);tip.appendChild(row);});
  tip.style.display='block';const bx=box.getBoundingClientRect();let left=ev.clientX-bx.left+14;
  if(left+tip.offsetWidth>bx.width)left=ev.clientX-bx.left-tip.offsetWidth-14;tip.style.left=left+'px';tip.style.top=(ev.clientY-bx.top+10)+'px';
}
hit.addEventListener('pointermove',show);hit.addEventListener('pointerleave',()=>{tip.style.display='none';ch.setAttribute('visibility','hidden');});
})();
"""


def table_html(df: pd.DataFrame, index_name: str | None = None) -> str:
    d = df.copy()
    if index_name is not None:
        d = d.reset_index().rename(columns={d.index.name or "index": index_name})
    head = "".join(f"<th>{html.escape(str(c))}</th>" for c in d.columns)
    rows = []
    for r in d.itertuples(index=False):
        cells = []
        for c, v in zip(d.columns, r):
            if isinstance(v, float) and (c in PCT_COLS or c.endswith("%")):
                s = "" if pd.isna(v) else f"{v:.2%}"
            elif isinstance(v, float):
                s = "" if pd.isna(v) else f"{v:,.3f}"
            else:
                s = str(v)
            cells.append(f"<td>{html.escape(s)}</td>")
        rows.append("<tr>" + "".join(cells) + "</tr>")
    return f'<div class="tablewrap"><table><thead><tr>{head}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>'


def build(summary: pd.DataFrame, trades: dict, eq: pd.DataFrame, n_symbols: int, period: str) -> str:
    curves = eq[[k for k in CHART if k in eq]]
    data = {"dates": [d.strftime("%Y-%m-%d") for d in curves.index],
            "series": [{"name": CHART[k], "values": [None if pd.isna(v) else round(float(v), 4) for v in curves[k]]}
                       for k in curves.columns]}
    legend = "".join(f'<span><i class="key" style="background:var(--series-{i + 1})"></i>{html.escape(CHART[k])}</span>'
                     for i, k in enumerate(curves.columns))
    show = summary[["strategy", "n_trades", "win_rate", "avg_net_return", "median_net_return", "avg_gross_return",
                    "max_drawdown", "cagr", "final_equity"]]
    yr = yearly_returns(trades)[[k for k in CHART if k in trades]].rename(columns={k: f"{v} %" for k, v in CHART.items()})
    eq_year = curves.groupby(curves.index.year).last().rename(columns=CHART)
    parts = [
        "<!DOCTYPE html><html lang='vi'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>",
        "<title>Backtest T+2 VN30</title><style>", CSS, "</style></head><body><main class='viz-root'>",
        "<h1>Backtest tín hiệu T+2 trên VN30 (thành phần rổ theo thời gian)</h1>",
        f"<div class='sub'>{n_symbols} mã, giai đoạn kiểm tra {html.escape(period)}. Tạo lúc {dt.datetime.now():%d/%m/%Y %H:%M}.</div>",
        f"<div class='disc'>{html.escape(DISCLAIMER)}</div>",
        "<p class='note'>Tín hiệu dùng dữ liệu tới hết phiên S; mua giá mở cửa phiên kế tiếp D, bán ATC phiên D+2; phí 0,15% mỗi chiều, "
        "thuế bán 0,1%, lô 100, bỏ lệnh khi mở cửa chạm trần. Mô hình huấn luyện walk-forward theo năm, ngưỡng chọn lồng. "
        "Chỉ tín hiệu khi mã thuộc rổ VN30 vào ngày tín hiệu (lịch sử rổ từ thông báo HOSE, từ 28/07/2014). "
        "Tín hiệu tối nay (python -m signals.tonight) dùng ngưỡng chọn lồng và học trên HOSE đủ thanh khoản "
        "(mục 'Cấu hình tín hiệu tối nay' bên dưới).</p>",
        "<h2>Đường vốn (thang log, bắt đầu 1,0)</h2>",
        "<p class='note'>Vốn chia 3 phần; mỗi ngày vào lệnh dùng một phần, chia đều cho các mã được chọn.</p>",
        f"<div class='legend'>{legend}</div><div id='chart'></div>",
        "<script type='application/json' id='eqdata'>", json.dumps(data).replace("</", "<\\/"), "</script>",
        "<h3 class='note'>Bảng số liệu của biểu đồ: vốn cuối mỗi năm</h3>", table_html(eq_year, "năm"),
        "<h2>So sánh chiến lược</h2>", table_html(show),
        "<p class='note'>'nested threshold': mỗi năm, ngưỡng được chọn chỉ từ lệnh đã đóng của các năm trước "
        "(backtest/reports/nested_threshold.md), nên không có thiên lệch chọn ngưỡng. Các dòng ngưỡng cố định "
        "được chọn khi đã biết kết quả: lạc quan. Năm 2018 chỉ dùng để chọn ngưỡng, không tính vào kết quả.</p>",
        "<h2>Lợi nhuận trung bình mỗi lệnh sau phí, theo năm</h2>", table_html(yr, "năm"),
    ]
    fee = REPORTS / "fee_sensitivity.csv"
    if fee.exists():
        f = pd.read_csv(fee)
        f = f[["fee_per_side", "strategy", "n_trades", "win_rate", "avg_net_return", "max_drawdown", "cagr"]]
        f = f.rename(columns={"fee_per_side": "phí mỗi chiều %"})
        parts += ["<h2>Độ nhạy theo phí</h2>", table_html(f)]
    surv = REPORTS / "survivorship.csv"
    if surv.exists():
        v = pd.read_csv(surv)
        v = v[["strategy", "universe", "n_symbols", "n_trades", "win_rate", "avg_net_return", "max_drawdown", "cagr"]]
        parts += ["<h2>Thiên lệch sống sót: rổ hôm nay so với rổ theo thời gian</h2>",
                  "<p class='note'>VN30 = 30 mã hôm nay áp cho quá khứ; VN30_PIT = mã thuộc rổ vào ngày tín hiệu (lịch sử rổ "
                  "từ thông báo HOSE, gồm mã đã rời rổ). Các phần khác của báo cáo dùng VN30_PIT. Chi tiết: "
                  "backtest/reports/survivorship.md.</p>", table_html(v.sort_values(["strategy", "universe"]))]
    hose = REPORTS / "hose_model.csv"
    if hose.exists():
        h = pd.read_csv(hose)
        h = h[["train_set", "model", "threshold", "n_trades", "win_rate", "avg_net_return", "max_drawdown", "cagr"]]
        parts += ["<h2>Huấn luyện trên HOSE so với chỉ VN30 (tín hiệu cho VN30)</h2>",
                  "<p class='note'>Chi tiết và AUC theo năm: backtest/reports/hose_model.md. Ở bảng này đặc trưng thị trường "
                  "tính trên các mã HOSE đủ thanh khoản cho cả hai mô hình, nên số của 'vn30' hơi khác bảng trên.</p>",
                  table_html(h)]
    tc = REPORTS / "tonight_config.csv"
    if tc.exists():
        c = pd.read_csv(tc)
        c = c[["config", "exit", "avg_hold_sessions", "n_trades", "win_rate", "avg_net_return", "max_drawdown", "cagr"]]
        parts += ["<h2>Cấu hình tín hiệu tối nay</h2>",
                  "<p class='note'>HGB, ngưỡng chọn lồng, VN30 theo thời gian. Luật đặt trước: HOSE thay VN30 chỉ khi cả lợi "
                  "nhuận TB/lệnh và CAGR cao hơn; ATR thay bán ATC D+2 chỉ khi CAGR cao hơn. Quyết định và số theo năm: "
                  "backtest/reports/tonight_config.md.</p>", table_html(c)]
    atr = REPORTS / "atr_exits.csv"
    if atr.exists():
        x = pd.read_csv(atr)
        keep = x["variant"].isin(["ATC D+2 (baseline)", "lồng (chọn mỗi năm)"])
        best = x[~keep].sort_values("cagr", ascending=False).groupby("signals").head(3)
        x = pd.concat([x[keep], best]).sort_values(["signals", "cagr"], ascending=[True, False])
        x = x[["signals", "variant", "avg_hold_sessions", "n_trades", "win_rate", "avg_net_return", "max_drawdown", "cagr"]]
        parts += ["<h2>Chốt lời / cắt lỗ theo ATR</h2>",
                  "<p class='note'>Mốc, biến thể chọn lồng mỗi năm và 3 biến thể có CAGR cao nhất (chọn khi đã biết kết quả). "
                  "Đường vốn chia 3 + N phần theo số phiên giữ thêm. Kết luận sinh từ số liệu: "
                  "backtest/reports/atr_exits.md.</p>", table_html(x)]
    parts += ["<h2>Giữ hay cắt khi đang lỗ</h2><p class='note'>Xem backtest/reports/hold_rule.md: giữ thêm tới D+3 hay D+5 "
              "không cải thiện kết quả một cách đáng tin, nên luật là bán ATC D+2.</p>",
              f"<div class='disc'>{html.escape(DISCLAIMER)}</div>",
              "<script>", JS, "</script></main></body></html>"]
    return "".join(parts)


def main():
    with connect() as con:
        prices = load_prices(con)
        cal = load_calendar(con)
    summary, trades, eq = run_all(prices, cal, E.Params())
    REPORTS.mkdir(exist_ok=True)
    summary.to_csv(REPORTS / "compare_strategies.csv", index=False)
    eq.to_csv(REPORTS / "equity_curves.csv")
    yearly_returns(trades).to_csv(REPORTS / "yearly_returns.csv")
    period = f"{eq.index.min():%d/%m/%Y} → {eq.index.max():%d/%m/%Y}"
    (REPORTS / "index.html").write_text(build(summary, trades, eq, prices["symbol"].nunique(), period), encoding="utf-8")
    print(f"Wrote {REPORTS / 'index.html'}\n{DISCLAIMER}")


if __name__ == "__main__":
    main()
