"""
Data quality checks (ТЗ раздел 7):
- missing candles
- duplicates
- invalid prices/volumes
- timezone consistency
"""
import pandas as pd
from pathlib import Path
from typing import List

TF_TO_MIN = {"1m": 1, "5m": 5, "15m": 15, "30m": 30, "1h": 60, "4h": 240, "1d": 1440}


def validate_file(path: Path, timeframe: str) -> List[str]:
    issues = []
    df = pd.read_csv(path)
    if df.empty:
        return ["empty file"]

    required = {"timestamp", "open", "high", "low", "close", "volume"}
    if not required.issubset(df.columns):
        issues.append(f"missing columns: {required - set(df.columns)}")
        return issues

    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
    if df["timestamp"].isna().any():
        issues.append("NaT timestamps")
    if not df["timestamp"].is_monotonic_increasing:
        issues.append("timestamps not monotonic")
    dup = df["timestamp"].duplicated().sum()
    if dup:
        issues.append(f"{dup} duplicate timestamps")

    # gaps
    step = pd.Timedelta(minutes=TF_TO_MIN[timeframe])
    diffs = df["timestamp"].diff().dropna()
    gaps = diffs[diffs > step]
    if len(gaps):
        issues.append(f"{len(gaps)} gaps (> {step})")

    # invalid prices
    for col in ["open", "high", "low", "close"]:
        if (df[col] <= 0).any():
            issues.append(f"non-positive {col}")
    if (df["high"] < df["low"]).any():
        issues.append("high < low")
    if (df["high"] < df[["open", "close"]].max(axis=1)).any():
        issues.append("high < max(open,close)")
    if (df["low"] > df[["open", "close"]].min(axis=1)).any():
        issues.append("low > min(open,close)")
    if (df["volume"] < 0).any():
        issues.append("negative volume")

    return issues


if __name__ == "__main__":
    RAW = Path(__file__).resolve().parent / "raw"
    for f in sorted(RAW.rglob("*.csv")):
        tf = f.stem
        issues = validate_file(f, tf)
        status = "✓ OK" if not issues else "✗ ISSUES"
        print(f"{status} {f.relative_to(RAW)}")
        for i in issues:
            print(f"    - {i}")
