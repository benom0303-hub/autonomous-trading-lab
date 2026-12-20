"""
LightGBM training + OOS validation.
- TRAIN: 2025-01 → 2026-06
- OOS:   2026-06 → 2026-12
- Target: direction на 16 баров (4 часа на 15m)
- Threshold: p > 0.65 для входа
"""
import pandas as pd
import numpy as np
import lightgbm as lgb
from pathlib import Path
from sklearn.model_selection import train_test_split
from core.ml_features import build_features, build_target
from backtesting.engine import run_backtest, BacktestConfig
from backtesting.metrics import calculate_metrics, bootstrap_pf_ci
from validation.bias_detection import check_trades
from core.verdict import compute_verdict

RAW = Path("/root/autonomous_trading_lab/data/raw")


def load_features(symbol: str, tf: str = "15m"):
    f = RAW / "bybit" / symbol / f"{tf}.csv"
    df = pd.read_csv(f)
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
    feats = build_features(df)
    target = build_target(df, horizon=16)
    # Drop rows with NaN in features or target
    valid = feats.notna().all(axis=1) & target.notna()
    # Also need last 16 bars to have target — drop last 16
    valid.iloc[-16:] = False
    X = feats[valid].reset_index(drop=True)
    y = target[valid].reset_index(drop=True)
    ts = df.loc[valid, "timestamp"].reset_index(drop=True)
    return X, y, ts, df


def train_model(X_train, y_train, X_val, y_val):
    model = lgb.LGBMClassifier(
        n_estimators=100,
        learning_rate=0.03,
        max_depth=4,
        num_leaves=15,
        min_child_samples=200,
        subsample=0.7,
        colsample_bytree=0.7,
        reg_alpha=1.0,
        reg_lambda=1.0,
        random_state=42,
        verbosity=-1,
    )
    model.fit(
        X_train, y_train,
        eval_set=[(X_val, y_val)],
        eval_metric="binary_logloss",
        callbacks=[lgb.early_stopping(20), lgb.log_evaluation(0)],
    )
    return model


def backtest_predictions(df, ts, probs, threshold=0.65, stop_m=1.5, target_m=4.0):
    """
    Trade only when model predicts HIGH confidence.
    prob > threshold → LONG
    prob < 1 - threshold → SHORT
    Otherwise — no trade.
    """
    # Build signal series aligned with df
    signal = pd.Series(0, index=df.index)
    prob_series = pd.Series(np.nan, index=df.index)
    for i, t in enumerate(ts):
        idx = df.index[df["timestamp"] == t]
        if len(idx) == 0:
            continue
        prob_series.loc[idx[0]] = probs[i]

    # Signal: LONG if prob > threshold, SHORT if prob < (1-threshold)
    signal[prob_series > threshold] = 1
    signal[prob_series < (1 - threshold)] = -1

    # Use engine
    def sig_fn(d):
        return signal.loc[d.index]
    cfg = BacktestConfig(stop_atr_mult=stop_m, target_atr_mult=target_m)
    trades = run_backtest(df, sig_fn, cfg)
    return trades, signal


def main():
    symbol = "SOL_USDT_USDT"
    print(f"=== LightGBM training on {symbol} 15m ===")
    X, y, ts, df = load_features(symbol, "15m")
    print(f"Features: {X.shape}, Target: {y.shape}")
    print(f"Target balance: {y.mean():.3f} (1=up, 0=down)")

    # Time split
    train_end = pd.Timestamp("2026-06-01", tz="UTC")
    train_mask = ts < train_end
    X_train, y_train = X[train_mask], y[train_mask].values
    X_oos, y_oos = X[~train_mask], y[~train_mask].values
    ts_train, ts_oos = ts[train_mask].reset_index(drop=True), ts[~train_mask].reset_index(drop=True)
    print(f"TRAIN: {len(X_train)} bars, OOS: {len(X_oos)} bars")

    # Train/validation split within TRAIN
    X_tr, X_val, y_tr, y_val = train_test_split(X_train, y_train, test_size=0.2, random_state=42, shuffle=False)
    print(f"Train inner: {len(X_tr)}, Val inner: {len(X_val)}")

    model = train_model(X_tr, y_tr, X_val, y_val)
    print("Model trained")

    # Accuracy on train and OOS
    tr_acc = (model.predict(X_tr) == y_tr).mean()
    val_acc = (model.predict(X_val) == y_val).mean()
    oos_acc = (model.predict(X_oos) == y_oos).mean()
    print(f"Accuracy: train={tr_acc:.3f}, val={val_acc:.3f}, OOS={oos_acc:.3f}")

    # Feature importance
    imp = pd.DataFrame({
        "feature": model.booster_.feature_name(),
        "importance": model.feature_importances_,
    }).sort_values("importance", ascending=False)
    print("\nTop-10 feature importance:")
    print(imp.head(10).to_string(index=False))

    # Backtest on OOS
    print("\n=== OOS Backtest (threshold=0.65) ===")
    oos_probs = model.predict_proba(X_oos)[:, 1]
    df_oos = df[df["timestamp"] >= train_end].reset_index(drop=True)
    trades, signal = backtest_predictions(df_oos, ts_oos, oos_probs, threshold=0.65)
    if len(trades) < 10:
        print(f"Only {len(trades)} trades — insufficient")
    else:
        m = calculate_metrics(trades)
        ci = bootstrap_pf_ci(trades["pnl"])
        bias = check_trades(trades)
        verdict, reason = compute_verdict(
            trade_count=m.trade_count,
            profit_factor=m.profit_factor,
            pf_ci_low=ci.get("pf_ci_low"),
            p_pf_le_1=ci.get("p_pf_le_1"),
            max_drawdown_pct=m.max_drawdown,
            bias_issues=bias,
        )
        print(f"Trades: {m.trade_count}, PF: {m.profit_factor:.3f}, WR: {m.win_rate*100:.1f}%")
        print(f"Net: {m.net_profit:.1f}, DD: {m.max_drawdown:.2f}%, CI_low: {ci['pf_ci_low']}")
        print(f"VERDICT: {verdict} — {reason}")


if __name__ == "__main__":
    main()
