"""Read-only backtest observations. Nothing here is an input to a trading rule."""

import csv
from decimal import Decimal
import math


# File names are also the complete download allowlist for these reports.
DATASETS = {
    "USD": {"short": "空头持仓", "financials": "公司财报"},
    "CNY": {"margin": "融资融券", "holders": "股东户数", "financials": "业绩公告"},
    "HKD": {"short": "须申报淡仓", "options": "期权持仓"},
}
ALPACA = {"quotes": "买卖报价", "trades": "逐笔成交"}
FILES = {"market.csv"} | {
    key + ".csv" for menu in (*DATASETS.values(), ALPACA) for key in menu
}


def sources(quote):
    if not quote or quote.get("offline"):
        return {}
    public = DATASETS.get(quote["currency"], {})
    if quote["currency"] == "USD" and quote["provider"] in ("Alpaca SIP", "Alpaca IEX"):
        return {**ALPACA, **public}
    return public


def snapshot(tape):
    """View of the same visible bars used by the ledger, with no warm-up rows."""
    return dict(
        candles=[[bar.op, bar.close, bar.low, bar.high] for bar in tape],
        volumes=[bar.volume for bar in tape],
        actions={
            str(i): [bar.split, bar.dividend]
            for i, bar in enumerate(tape)
            if bar.split != 1 or bar.dividend
        },
    )


def _clean(pair, factor):
    if not isinstance(pair, (list, tuple)) or len(pair) != 2:
        return [None, None]
    trades, vwap = pair
    if type(trades) is not int or not 0 <= trades < 2**53:
        trades = None
    if type(vwap) not in (int, float) or not 0 < vwap <= 1e18 or not math.isfinite(vwap):
        vwap = None
    elif factor != 1:
        vwap = float(round(Decimal(str(vwap)) / factor, 8))
    return [trades, vwap]


def attach(output, result, body):
    """Export only the displayed interval and the exact OHLC used for its chart."""
    meta, chart, labels = result["meta"], result["chart"], result["dates"]
    quote = meta.get("quote")
    currency = meta.get("currency", "USD")
    source = quote["provider"] if quote else ("DEMO" if meta["demo"] else "CSV")
    result["market_sources"] = sources(quote)
    # Never accept internal quote annotations from a demo or a file request.
    if quote and source in ("Alpaca SIP", "Alpaca IEX"):
        factors = body.get("_factors", {})
        if meta.get("minutes"):
            activity = chart.get("activity", [None] * len(labels))
        else:
            daily = body.get("_activity", {})
            activity = [daily.get(day) for day in labels]
        chart["activity"] = [
            _clean(pair, factors.get(label[:10], 1))
            for label, pair in zip(labels, activity, strict=True)
        ]
    with (output / "market.csv").open("x", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow([
            "symbol", "bar_start", "timeframe", "currency", "open", "high", "low", "close",
            "volume", "trade_count", "vwap", "split", "dividend", "source",
        ])
        for i, (label, candle, volume) in enumerate(
            zip(labels, chart["candles"], chart["volumes"], strict=True)
        ):
            opening, close, low, high = candle
            split, dividend = chart["actions"].get(str(i), (1, 0))
            pair = chart["activity"][i] if "activity" in chart else (None, None)
            writer.writerow([
                meta["symbol"], label, meta["timeframe"], currency, opening, high, low, close,
                volume, *pair, split, dividend, source,
            ])
