"""
Bybit REST API direct download for funding rate + open interest.
Uses pagination via endTime (up to 2 years).
"""
import requests
import pandas as pd
from pathlib import Path
from datetime import datetime, timezone

RAW_DIR = Path(__file__).resolve().parent / "raw"


def fetch_funding_bybit(symbol: str, start_ms: int, end_ms: int):
    all_rows = []
    end_time = end_ms
    while end_time > start_ms:
        url = "https://api.bybit.com/v5/market/funding/history"
        params = {
            "category": "linear",
            "symbol": symbol,
            "limit": 200,
            "endTime": end_time,
        }
        r = requests.get(url, params=params, timeout=30)
        data = r.json()
        if data.get("retCode") != 0:
            print(f"  error: {data.get('retMsg')}")
            break
        rows = data.get("result", {}).get("list", [])
        if not rows:
            break
        all_rows.extend(rows)
        # last row is earliest in this batch
        last_ts = int(rows[-1]["fundingRateTimestamp"])
        if last_ts >= end_time:
            break
        end_time = last_ts - 1
    return all_rows


def main():
    symbol = "SOLUSDT"
    start_ms = int(datetime(2025, 1, 1, tzinfo=timezone.utc).timestamp() * 1000)
    end_ms = int(datetime(2026, 12, 1, tzinfo=timezone.utc).timestamp() * 1000)

    print(f"Fetching funding for {symbol} ...")
    rows = fetch_funding_bybit(symbol, start_ms, end_ms)
    print(f"Got {len(rows)} rows")

    df = pd.DataFrame(rows)
    if len(df) == 0:
        return
    df = df.rename(columns={"fundingRateTimestamp": "timestamp", "fundingRate": "funding_rate"})
    df["timestamp"] = pd.to_datetime(df["timestamp"].astype("int64"), unit="ms", utc=True)
    df = df[["timestamp", "funding_rate"]].sort_values("timestamp")
    out = RAW_DIR / "bybit" / "SOL_USDT_USDT" / "funding.csv"
    df.to_csv(out, index=False)
    print(f"✓ Saved: {out} ({len(df)} rows)")
    print(f"  Range: {df['timestamp'].min()} .. {df['timestamp'].max()}")


if __name__ == "__main__":
    main()
