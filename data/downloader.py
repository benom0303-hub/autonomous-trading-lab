"""
Download fresh OHLCV from Bybit via CCXT.
Retry with backoff — устойчиво к мобильной сети.
"""
import ccxt
import pandas as pd
from pathlib import Path
from datetime import datetime, timezone
import time
import argparse
import sys

RAW_DIR = Path(__file__).resolve().parent / "raw"


def make_exchange(exchange_id: str):
    ex = getattr(ccxt, exchange_id)({
        "enableRateLimit": True,
        "timeout": 30000,  # 30s вместо 10s
    })
    return ex


def fetch_batch_with_retry(ex, symbol, timeframe, since_ms, limit, max_retries=5):
    delay = 2
    for attempt in range(1, max_retries + 1):
        try:
            return ex.fetch_ohlcv(symbol, timeframe=timeframe, since=since_ms, limit=limit)
        except (ccxt.RequestTimeout, ccxt.NetworkError, ccxt.ExchangeNotAvailable) as e:
            print(f"  retry {attempt}/{max_retries} after {delay}s: {type(e).__name__}")
            time.sleep(delay)
            delay = min(delay * 2, 30)
    raise RuntimeError(f"Failed after {max_retries} retries: {symbol} {timeframe}")


def fetch_ohlcv(exchange_id: str, symbol: str, timeframe: str, since_ms: int, limit: int = 1000):
    ex = make_exchange(exchange_id)
    all_rows = []
    while True:
        batch = fetch_batch_with_retry(ex, symbol, timeframe, since_ms, limit)
        if not batch:
            break
        all_rows.extend(batch)
        last_ts = batch[-1][0]
        if last_ts == since_ms:
            break
        since_ms = last_ts + 1
        time.sleep(max(ex.rateLimit / 1000, 0.5))
    return all_rows


def save(symbol: str, timeframe: str, rows: list, exchange_id: str):
    out_dir = RAW_DIR / exchange_id / symbol.replace("/", "_").replace(":", "_")
    out_dir.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame(rows, columns=["timestamp", "open", "high", "low", "close", "volume"])
    df["timestamp"] = pd.to_datetime(df["timestamp"], unit="ms", utc=True)
    df = df.drop_duplicates(subset=["timestamp"]).sort_values("timestamp")
    out = out_dir / f"{timeframe}.csv"
    df.to_csv(out, index=False)
    print(f"✓ {out} ({len(df)} rows, {df['timestamp'].min()} .. {df['timestamp'].max()})")
    return out


def needs_download(out: Path, min_rows: int = 1000) -> bool:
    if not out.exists():
        return True
    try:
        n = sum(1 for _ in open(out)) - 1
        return n < min_rows
    except Exception:
        return True


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--exchange", default="bybit")
    ap.add_argument("--symbols", nargs="+", default=["BTC/USDT:USDT", "ETH/USDT:USDT", "SOL/USDT:USDT"])
    ap.add_argument("--timeframes", nargs="+", default=["1h", "4h"])
    ap.add_argument("--since", default="2024-01-01")
    ap.add_argument("--until", default="2026-12-01")
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()

    since_ms = int(datetime.fromisoformat(args.since).replace(tzinfo=timezone.utc).timestamp() * 1000)
    until_ms = int(datetime.fromisoformat(args.until).replace(tzinfo=timezone.utc).timestamp() * 1000)

    # Для 5m режем период на куски по 90 дней — Bybit отдаёт 10016 на длинные запросы
    def chunk_ranges(since_ms, until_ms, tf):
        if tf != "5m":
            return [(since_ms, until_ms)]
        chunk = 7 * 24 * 3600 * 1000  # 7 дней (Bybit 5m limit)
        ranges = []
        cur = since_ms
        while cur < until_ms:
            nxt = min(cur + chunk, until_ms)
            ranges.append((cur, nxt))
            cur = nxt
        return ranges

    for sym in args.symbols:
        for tf in args.timeframes:
            out_dir = RAW_DIR / args.exchange / sym.replace("/", "_").replace(":", "_")
            out = out_dir / f"{tf}.csv"
            if not args.force and not needs_download(out, min_rows=500):
                print(f"↷ skip {sym} {tf} (already exists)")
                continue
            print(f"\n→ {args.exchange} {sym} {tf}")
            all_rows = []
            for start, end in chunk_ranges(since_ms, until_ms, tf):
                print(f"  chunk {start}..{end}")
                try:
                    rows = fetch_ohlcv(args.exchange, sym, tf, start)
                    rows = [r for r in rows if r[0] <= end]
                    all_rows.extend(rows)
                    time.sleep(1.0)
                except Exception as e:
                    print(f"  ✗ chunk failed: {type(e).__name__}: {e}", file=sys.stderr)
                    time.sleep(2)
            if all_rows:
                save(sym, tf, all_rows, args.exchange)
            else:
                print(f"✗ no data for {sym} {tf}")
