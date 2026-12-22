-- Technical indicators per symbol and session. Windows count rows (sessions the symbol traded), so a
-- suspension shortens nothing; indicators stay null until the window is full.
-- RSI14 and ATR14 use simple 14-session averages (Cutler RSI, SMA ATR), not Wilder smoothing.
-- ret_t2 / ret_t3 look INTO THE FUTURE (close of the 2nd / 3rd next session vs today's close): labels for
-- research only, never features.
with p as (
    select
        symbol, trade_date, open, high, low, close, volume, prev_close, is_zero_volume,
        close - prev_close as chg,
        greatest(high - low, abs(high - prev_close), abs(low - prev_close)) as true_range
    from {{ ref('fct_daily_prices') }}
), ind as (
    select
        *,
        case when count(close) over w5  = 5  then avg(close) over w5  end            as ma5,
        case when count(close) over w20 = 20 then avg(close) over w20 end            as ma20,
        case when count(close) over w50 = 50 then avg(close) over w50 end            as ma50,
        case when count(chg) over w14 = 14
             then avg(greatest(chg, 0)) over w14 end                                as avg_gain14,
        case when count(chg) over w14 = 14
             then avg(greatest(-chg, 0)) over w14 end                               as avg_loss14,
        case when count(true_range) over w14 = 14 then avg(true_range) over w14 end as atr14,
        case when count(volume) over prev20 = 20 then avg(volume) over prev20 end   as vol_avg20,
        lead(close, 2) over s                                                       as close_t2,
        lead(close, 3) over s                                                       as close_t3
    from p
    window
        s      as (partition by symbol order by trade_date),
        w5     as (partition by symbol order by trade_date rows between 4 preceding and current row),
        w14    as (partition by symbol order by trade_date rows between 13 preceding and current row),
        w20    as (partition by symbol order by trade_date rows between 19 preceding and current row),
        w50    as (partition by symbol order by trade_date rows between 49 preceding and current row),
        prev20 as (partition by symbol order by trade_date rows between 20 preceding and 1 preceding)
)
select
    symbol,
    trade_date,
    open,
    high,
    low,
    close,
    volume,
    ma5,
    ma20,
    ma50,
    case when avg_loss14 = 0 and avg_gain14 = 0 then 50
         when avg_loss14 = 0 then 100
         else 100 - 100 / (1 + avg_gain14 / avg_loss14) end  as rsi14,
    atr14,
    atr14 / nullif(close, 0)                                 as atr14_pct,
    vol_avg20,
    volume / nullif(vol_avg20, 0)                            as vol_ratio20,
    close_t2 / nullif(close, 0) - 1                          as ret_t2,
    close_t3 / nullif(close, 0) - 1                          as ret_t3
from ind
