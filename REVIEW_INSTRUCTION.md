# Autonomous AI Trading Laboratory — Review Request

## 🎯 Цель проекта


**Главный принцип:** Достоверность > Потенциальная прибыльность.

**Что это НЕ:** Не торговый бот. Не «предсказатель цены». Не «грааль».

**Что это:** Инструмент, который:
1. Проверяет гипотезы статистически (Bootstrap, OOS, multiple testing)
2. Отсеивает overfitting (cross-pair, parameter plateau)
3. Не пропускает шум в реальную торговлю

---

## 📊 Что уже проверено (Phase 1–3)

### Phase 1 — Research Foundation
- **87 экспериментов** (5 гипотез × 3 пары × 2 ТФ)
- **5 базовых гипотез:** trend_following_ema, mean_reversion_bollinger, momentum_roc, breakout_donchian, volatility_expansion
- **2 LLM-гипотезы:** volatility_regime_mean_reversion, donchian_trend_filter_breakout
- **Результат:** все REJECTED (PF < 1.0 или CI_low < 1.0)

### Phase 2 — Market Intelligence + R:R + ML
- **Regime Detector** — ADX + ATR percentile + EMA200
- **SMC Detectors** — BOS, CHoCH, FVG, Liquidity Sweep
- **R:R Grid Search** — 492 комбинации (8 гипотез × 3 пары × 25 R:R)
- **Топ-4** → OOS → **cross-pair** → **отсеяны**
- **ML (LightGBM)** — 27 фич, accuracy **49.5%** (случайность)

### Phase 3 — Funding + MTF
- **Funding** — 2200 строк, 5 гипотез (extreme, reversal, persistence) → все REJECTED
- **MTF** — 15m структура + 5m вход → все REJECTED (PF 0.79–0.96)

### Финальный вердикт Phase 1–3
**Edge не найден.** Ни одна стратегия не прошла все фильтры (Bootstrap, OOS, cross-pair, Bonferroni, plateau).

---

## 🔬 Ключевые инсайты

### Что работает (инфраструктура)
1. **Regime Detector** — корректен (HIGH_VOL 31.2% на 15m)
2. **SMC Detectors** — корректны (BOS 4465, CHoCH 2348, FVG 6474, Sweep 7810)
3. **R:R optimization** — находит кандидатов
4. **OOS** — работает (отсеял breakout_donchian ETH: TRAIN PF 2.18 → OOS PF 0.60)
5. **Cross-pair** — работает (отсеял smc_bos_only SOL: BTC 0.77, ETH 1.48)
6. **Multiple testing** — работает (1476 тестов → ~74 случайных)
7. **ML** — работает (early stopping, feature importance)

### Что не работает (edge)
1. **Простые индикаторы** — EMA, Donchian, Bollinger, RSI — шум
2. **SMC** — BOS/CHoCH/FVG — overfitting на конкретной паре
3. **R:R optimization** — не создаёт edge, только усиливает
4. **ML** — accuracy 49.5% (случайность)
5. **Funding** — не directional (carry, не сигнал)
6. **MTF** — слишком много сделок → комиссии съедают

### Главные убийцы edge
1. **Комиссии 0.15% на круг** — съедают 75–125% капитала при 500+ сделках
2. **Multiple testing** — 1476 тестов → Bonferroni убивает значимость
3. **Cross-pair** — стратегия должна работать везде, не только на одной паре
4. **Эффективность рынка** — direction на 4 часа непредсказуем на 15m

---

## 📁 Что в архивах

### lab_code.zip (код + отчёты)
- `core/` — инфраструктура (orchestrator, regime, SMC, ML, funding, MTF)
- `backtesting/` — движок (engine.py, metrics.py)
- `validation/` — bias detection
- `data/downloader.py`, `data/validator.py` — загрузка и проверка
- `reports/` — PHASE1_REPORT.md, PHASE2_REPORT.md, grid_search_*.csv, llm_analysis.json
- `database/experiments.db` — SQLite (87+ экспериментов)
- `README.md` — описание
- `docs/METHODOLOGY.md` — методология

### lab_data.zip (CSV данные)
- `data/raw/bybit/BTC_USDT_USDT/{15m,1h,4h}.csv`
- `data/raw/bybit/ETH_USDT_USDT/{15m,1h,4h}.csv`
- `data/raw/bybit/SOL_USDT_USDT/{15m,1h,4h}.csv`
- `data/raw/binance/ETH_USDT_USDT/5m.csv` (201k строк)
- `data/raw/bybit/SOL_USDT_USDT/funding.csv` (2200 строк)
- `data/raw/bybit/SOL_USDT_USDT/open_interest.csv` (200 строк)

**Формат CSV:** `timestamp, open, high, low, close, volume` (OHLCV)
**Период:** 2025-01-01 → 2026-12-01
**Таймфреймы:** 5m, 15m, 1h, 4h

### lab_full.zip (всё вместе)
- `lab_code/` + `lab_data/` + `lab_review/`

---

## 🎯 Что мы хотим от ревью

### 1. Аудит кода
- Найти **баги** в `core/`, `backtesting/`
- Найти **lookahead bias** (использование будущих данных)
- Найти **edge cases** (NaN, zero division, etc.)
- Проверить **правильность** метрик (PF, Sharpe, Sortino, DD, Bootstrap)
- Проверить **правильность** bias detection

### 2. Аудит методологии
- Правильно ли мы делаем **OOS split**? (TRAIN: 2025-01 → 2026-06, OOS: 2026-06 → 2026-12)
- Правильно ли **Bootstrap** (n=2000, seed=42)?
- Правильно ли **Bonferroni** (p_adj = p × n_tests)?
- Правильно ли **cross-pair validation**?
- Что мы **упустили** в статистике?

### 3. Новые гипотезы
- **Order flow** (bid/ask, volume delta, CVD)
- **Funding arbitrage** (long Bybit + short Binance)
- **Volatility surface** (options, IV)
- **On-chain** (whale movements, exchange flows)
- **Sentiment** (news, social media)
- **Multi-timeframe** (но с жёстким фильтром — не каждый BOS)
- **ML на order flow** (не только OHLCV)

### 4. Архитектурные советы
- Как улучшить **оркестрацию**?
- Как улучшить **БД** (SQLite → PostgreSQL)?
- Как улучшить **тестирование** (pytest coverage)?
- Как улучшить **автоматизацию** (GLM-5 + Open WebUI)?

---

## ❌ Что НЕ нужно

- ❌ «Попробуй MACD» — это уже проходили
- ❌ «Добавь RSI» — фичи уже есть
- ❌ «Попробуй нейросеть» — ML уже был (LightGBM)
- ❌ «Увеличь R:R» — grid search уже был (492 комбинации)
- ❌ «Попробуй на 1m» — комиссии съедят всё
- ❌ «Гарантируй прибыль» — невозможно

---

## 📝 Формат ответа


### A. Аудит кода (баги)
- Файл: строка: проблема: рекомендация

### B. Аудит методологии (статистика)
- Что упустили: рекомендация

### C. Новые гипотезы (ранжированные по перспективности)
1. Гипотеза: описание: как проверить
2. ...

### D. Архитектурные советы
- Что улучшить: почему

### E. Главный вывод
- «Edge есть / нет / нужны другие данные»

---

## 💡 Главный вопрос

**Мы проверили 87+ экспериментов, 6 направлений (Regime, SMC, R:R, ML, Funding, MTF). Edge не найден.**

**Вопрос:**
1. **Где мы могли ошибиться?** (баги, lookahead, статистические ошибки)
2. **Какие гипотезы мы упустили?** (order flow, arbitrage, on-chain)
3. **Есть ли смысл продолжать?** (или рынок эффективен)

**Честный ответ — ценнее, чем «попробуй ещё это».**
