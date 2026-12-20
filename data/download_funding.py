"""
Download Funding Rate and Open Interest history from Bybit/Binance via CCXT.
"""
import ccxt
import pandas as pd
from pathlib import Path
from datetime import datetime, timezone
import time
import argparse

RAW_DIR = Path(__file__).resolve().parent / "raw"


def make_exchange(exchange_id: str):
    return getattr(ccxt, exchange_id)({
        "enableRateLimit": True,
        "timeout": 30000,
    })


def fetch_funding(ex, symbol, since_ms, max_retries=5):
    """Fetch funding rate history."""
    all_rows = []
    delay = 2
    for attempt in range(max_retries):
        try:
            batch = ex.fetch_funding_rate_history(symbol, since=since_ms, limit=1000)
            if not batch:
                break
            all_rows.extend(batch)
            last_ts = batch[-1]["timestamp"]
            if last_ts == since_ms:
                break
            since_ms = last_ts + 1
            time.sleep(max(ex.rateLimit / 1000, 0.5))
            return all_rows
        except Exception as e:
            print(f"  retry {attempt+1}/{max_retries}: {type(e).__name__}")
            time.sleep(delay)
            delay = min(delay * 2, 30)
    return all_rows


def fetch_open_interest(ex, symbol, since_ms, max_retries=5):
    """Fetch open interest history (may not be supported by all exchanges)."""
    all_rows = []
    delay = 2
    for attempt in range(max_retries):
        try:
            batch = ex.fetch_open_interest_history(symbol, since=since_ms, limit=500)
            if not batch:
                break
            all_rows.extend(batch)
            last_ts = batch[-1]["timestamp"]
            if last_ts == since_ms:
                break
            since_ms = last_ts + 1
            time.sleep(max(ex.rateLimit / 1000, 0.5))
            return all_rows
        except Exception as e:
            print(f"  retry {attempt+1}/{max_retries}: {type(e).__name__}")
            time.sleep(delay)
            delay = min(delay * 2, 30)
    return all_rows


def save_funding(exchange_id, symbol, rows):
    out_dir = RAW_DIR / exchange_id / symbol.replace("/", "_").replace(":", "_")
    out_dir.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame(rows)
    if "timestamp" in df.columns:
        df["timestamp"] = pd.to_datetime(df["timestamp"], unit="ms", utc=True)
    out = out_dir / "funding.csv"
    df.to_csv(out, index=False)
    print(f"✓ {out} ({len(df)} rows)")
    return out


def save_oi(exchange_id, symbol, rows):
    out_dir = RAW_DIR / exchange_id / symbol.replace("/", "_").replace(":", "_")
    out_dir.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame(rows)
    if "timestamp" in df.columns:
        df["timestamp"] = pd.to_datetime(df["timestamp"], unit="ms", utc=True)
    out = out_dir / "open_interest.csv"
    df.to_csv(out, index=False)
    print(f"✓ {out} ({len(df)} rows)")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--exchange", default="bybit")
    ap.add_argument("--symbols", nargs="+", default=["BTC/USDT:USDT", "ETH/USDT:USDT", "SOL/USDT:USDT"])
    ap.add_argument("--since", default="2025-01-01")
    ap.add_argument("--until", default="2026-12-01")
    args = ap.parse_args()

    since_ms = int(datetime.fromisoformat(args.since).replace(tzinfo=timezone.utc).timestamp() * 1000)
    until_ms = int(datetime.fromisoformat(args.until).replace(tzinfo=timezone.utc).timestamp() * 1000)

    ex = make_exchange(args.exchange)
    for sym in args.symbols:
        print(f"\n→ {args.exchange} {sym} funding")
        try:
            rows = fetch_funding(ex, sym, since_ms)
            rows = [r for r in rows if r.get("timestamp", 0) <= until_ms]
            if rows:
                save_funding(args.exchange, sym, rows)
            else:
                print(f"  ✗ no funding data")
        except Exception as e:
            print(f"  ✗ funding failed: {type(e).__name__}: {e}")

        print(f"\n→ {args.exchange} {sym} open_interest")
        try:
            rows = fetch_open_interest(ex, sym, since_ms)
            rows = [r for r in rows if r.get("timestamp", 0) <= until_ms]
            if rows:
                save_oi(args.exchange, sym, rows)
            else:
                print(f"  ✗ no OI data")
        except Exception as e:
            print(f"  ✗ OI failed: {type(e).__name__}: {e}")


if __name__ == "__main__":
    main()
