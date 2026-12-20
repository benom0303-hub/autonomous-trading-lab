# Autonomous AI Trading Laboratory — Phase 2 Report

**Дата:** 2026-12-21
**Версия:** 1.0
**Статус:** Phase 2 завершена (Market Intelligence + ML)

---

## 1. Что реализовано

### Market Regime Detector
- `core/regime_detector.py` — ADX + ATR percentile + EMA(200)
- Режимы: HIGH_VOL, LOW_VOL, TREND_UP, TREND_DOWN, RANGE, UNKNOWN

### SMC Detectors
- `core/smc_detectors.py` — BOS, CHoCH, FVG, Liquidity Sweep
- Частоты (15m ETH): BOS ~4465, CHoCH ~2348, FVG ~6474, Sweep ~7810

### R:R Optimization
- `backtesting/engine.py` — параметризация stop/target (ATR-множители)
- `core/grid_search_rr.py` — 492 комбинации (8 гипотез × 3 пары × 25 R:R)
- Результат: 6 комбинаций с CI_low > 1.0

### ML (LightGBM)
- `core/ml_features.py` — 27 фич (ret, atr, rsi, volume, regime, SMC)
- `core/ml_train.py` — LightGBM, TRAIN/OOS
- `target` — direction на 16 баров (4 часа)

---

## 2. Результаты

### Regime Analysis
- `vol_exp` на 15m: HIGH_VOL даёт PF 1.509, CI_low 1.017 (in-sample)
- Фильтр HIGH_VOL нестабилен (TRAIN 1.04, OOS 1.50)
- **Вывод:** Regime Detector не дал VALIDATED

### R:R Grid Search
- **Top-4** → OOS → cross-pair

| Candidate | Pair | TRAIN PF | OOS PF | Cross-pair |
|---|---|---|---|---|
| breakout_donchian 1.5/3.0 | ETH | 2.178 | 0.596 | — (overfitting) |
| smc_bos_only 1.5/4.0 | SOL | 2.172 | 1.881 | BTC 0.77, ETH 1.48 |
| smc_bos_only 2.0/4.0 | SOL | 1.700 | 2.378 | BTC 0.68, ETH skip |
| smc_choch_with_fvg 3.0/4.0 | BTC | 1.334 | 2.771 | ETH 0.84, SOL 0.84 |

**Cross-pair validation — отсеяла обоих.**

### SOL Deep Check (smc_bos_only 1.5/4.0)
- **Quarterly:** 4 из 7 кварталов PF > 1.2, 2 из 7 PF < 1.0 — **нестабильно**
- **Parameter plateau:** нет (единичная точка, соседи PF 1.1–1.2)
- **Timeframe:** 1h PF 0.284 — **провал**
- **Вердикт:** overfitting

### ML (LightGBM)
- **Accuracy:** train=55.3%, val=49.8%, **OOS=49.5%** — **случайность**
- **Logloss:** 0.693 — **идеальная случайность**
- **OOS backtest:** 0 trades при threshold=0.65
- **Вердикт:** ML не дал edge

---

## 3. Ключевые выводы

### ❌ Edge не найден
1. **Regime Detector** — не дал VALIDATED
2. **SMC** — overfitting на конкретной паре
3. **R:R optimization** — кандидаты не прошли cross-pair
4. **ML** — accuracy 49.5% (случайность)

### ✅ Что работает
1. **Regime Detector** — корректен (распределение 31% HIGH_VOL)
2. **SMC Detectors** — корректны (сотни событий, симметрия)
3. **R:R optimization** — находит кандидатов
4. **OOS** — работает (отсеял breakout_donchian ETH)
5. **Cross-pair** — работает (отсеял smc_bos_only SOL, smc_choch_with_fvg BTC)
6. **Multiple testing** — работает (1476 тестов → ~74 случайных)
7. **ML** — работает (early stopping, feature importance)

### ⚠️ Почему так
1. **1476 тестов** — multiple testing жёстко наказывает
2. **Cross-pair** — фундаментальный фильтр
3. **Мало сделок** — 16–29 на OOS → CI широкий
4. **Комиссии 0.15%** — съедают часть edge
5. **Рынок эффективен** — direction на 4 часа непредсказуем на 15m
6. **ML фичи** — ret, atr, rsi, regime, SMC — не предсказывают direction

---

## 4. Следующий этап — Phase 3

### Варианты:
1. **Order flow / Funding rate / On-chain** — не directional (carry, arbitrage)
2. **Multi-timeframe** — 15m структура + 5m вход
3. **Portfolio** — комбинации стратегий
4. **Автоматизация** — GLM-5 + Open WebUI

### Шанс на edge:
- **Order flow** — 25–35% (но сложнее в исполнении)
- **Multi-timeframe** — 15–20%
- **Portfolio** — 10–15%
- **Автоматизация** — не про edge, а про скорость

---

## 5. Финальный вердикт Phase 2

**Edge не найден.**
- Regime, SMC, R:R, ML — **ни одно** не дало VALIDATED
- **Лаборатория работает правильно** — не пропускает overfitting
- **Честный результат** — ценнее «подогнанной прибыльности»

---

_Отчёт сгенерирован автоматически. Честный результат: edge не подтверждён статистически._
