# Autonomous AI Trading Laboratory — Phase 1 Report

**Дата:** 2026-12-18
**Версия:** 1.0
**Статус:** Phase 1 завершена (Research Foundation)

---

## 1. Что реализовано

### Инфраструктура
- `core/llm_client.py` — OpenRouter (openrouter/free) + fallback + кэш
- `core/telegram_notify.py` — уведомления
- `core/experiment_manager.py` — SQLite БД (experiments, hypotheses, reports)
- `core/orchestrator.py` — полный цикл
- `core/verdict.py` — формальные правила вердикта
- `core/reporter.py` — Markdown-отчёты
- `core/analyze_cycle.py` — разбор БД
- `core/llm_analyst.py` — LLM-анализ + генерация гипотез
- `core/hypotheses.py` — 5 базовых гипотез
- `core/hypotheses_v2.py` — 2 гипотезы от LLM
- `core/grid_search_15m.py` — grid search
- `core/oos_check.py` — OOS-проверка
- `core/calibration_test.py` — калибровка

### Данные
- `data/downloader.py` — CCXT (Bybit, Binance), retry, chunks
- `data/validator.py` — 9 проверок качества
- `data/raw/bybit/{BTC,ETH,SOL}_USDT_USDT/{15m,1h,4h}.csv` — 9 файлов
- `data/raw/binance/ETH_USDT_USDT/5m.csv` — 201 313 rows (скачано, валидно)

### Движок
- `backtesting/engine.py` — event-driven, no lookahead, intrabar_exit flag
- `backtesting/metrics.py` — PF, WR, Sharpe, Sortino, Calmar, DD, Expectancy + Bootstrap CI
- `validation/bias_detection.py` — lookahead, repainting, invalid stop

---

## 2. Результаты экспериментов

### Всего: 87 экспериментов

| Вердикт | Количество |
|---|---|
| REJECTED | 76 |
| INSUFFICIENT_DATA | 11 |
| VALIDATION_PENDING | 0 |
| VALIDATED | 0 |

### Калибровка (синтетика)
- **VALIDATION_PENDING** — система пропускает edge (не VALIDATED, а pending OOS). Вердикт-логика работает в обе стороны.

### Grid search (102 комбинации на 15m)
- Лучший кандидат: `ETH vol_exp as=5,al=30,thr=1.2`
  - PF 1.388, 136 сделок, CI_low 1.004, p_le_1 0.025
  - **Но**: Bonferroni p_adj = 2.55 (не значимо после поправки на 102 теста)

### OOS-проверка (15m)
| Period | Trades | PF | WR | Net PnL | DD | CI_low | p_le_1 |
|---|---|---|---|---|---|---|---|
| TRAIN | 93 | 1.427 | 44.1% | +2749 | -9.61% | 0.947 | 0.044 |
| OOS | 44 | 1.266 | 40.9% | +777 | -7.99% | 0.669 | 0.222 |
| FULL | 136 | 1.388 | 43.4% | +3900 | -9.61% | 1.004 | 0.025 |

**Вывод:** стратегия не развалилась на OOS (PF 1.266), но 44 сделки → CI_low 0.669 → статистически не доказано.


### OOS-проверка (5m) — финальный тест кандидата
| Period | Trades | PF | WR | Net PnL | DD | CI_low | p_le_1 |
|---|---|---|---|---|---|---|---|
| TRAIN (5m) | 365 | 0.943 | 34.8% | -1701.42 | -47.36% | 0.754 | 0.701 |
| OOS (5m) | 144 | 0.906 | 34.7% | -850.08 | -25.74% | 0.619 | 0.714 |
| FULL (5m) | 505 | 0.933 | 34.7% | -2497.48 | -57.23% | 0.769 | 0.774 |

**Вывод:** стратегия `volatility_expansion` на 5m **полностью развалилась** (PF 0.933 < 1.0, net_pnl отрицательный, DD -57%). Это подтверждает, что PF 1.39 на 15m был **статистическим шумом**, а не реальным edge. **Лаборатория правильно отклонила стратегию.**

---

## 3. Ключевые выводы

### ✅ Что работает
1. **Вердикт-логика** — калибровка VALIDATION_PENDING (система пропускает edge), реальные стратегии REJECTED
2. **Multiple testing correction** — Bonferroni убил единственного кандидата
3. **OOS-проверка** — TRAIN vs OOS разделение работает
4. **Bias detection** — repainting найден и исправлен (intrabar_exit flag)
5. **LLM-анализ** — генерирует гипотезы, сохраняет в БД
6. **Данные** — 9 файлов, все валидны, 67k баров на 15m

### ❌ Что не подтверждено
1. **Edge не найден** — ни одна стратегия не прошла multiple testing
2. **Кандидат `ETH vol_exp`** — на грани (PF 1.39, но p_adj 2.55)
3. **5m** — в процессе (может дать больше сделок, но не гарантирует edge)

### ⚠️ Что нужно для прогресса
1. **5m данные** — ~400 сделок вместо 136 → CI сузится
2. **Новые гипотезы** — SMC (Phase 3), ML (Phase 3)
3. **Больше данных** — 1m, больше пар
4. **Paper trading** — только после VALIDATED

---

## 4. Технические детали

### Комиссии
- Bybit taker: 0.055% × 2 = 0.11%
- Slippage: 0.02% × 2 = 0.04%
- **Итого на круг: ~0.15%**
- Примечание: в `metrics.py` колонка `slippage` = 0.0, потому что slippage уже включён в цену входа/выхода в engine

### Движок
- Вход: `next_bar.open` (no lookahead)
- Выход: проверка `high/low` каждого бара
- Stop: 1×ATR, Target: 2×ATR
- Position sizing: 1% риска на сделку
- `intrabar_exit` flag — если стоп/тейк сработал на баре входа (внутрибарный выход), сделка помечается, но не считается repainting

### База данных
- SQLite: `database/experiments.db`
- 87 записей experiments
- 87 записей experiments (orchestrator)
- 102 записи в `reports/grid_search_15m.csv` (grid search — CSV, не БД)
- 2 hypotheses (от LLM)
- 87 reports (Markdown)

---

## 5. Следующие шаги (Phase 2+)

1. **5m OOS** — после скачивания ETH 5m
2. **SMC Research** (Phase 3) — BOS/CHoCH/FVG/OB детекторы
3. **ML Research** (Phase 3) — LightGBM/XGBoost на фичах
4. **Multi-timeframe** — 15m структура + 5m вход
5. **Portfolio** — комбинации стратегий
6. **Paper Trading** — после VALIDATED

---

_Отчёт сгенерирован автоматически. Честный результат: edge не подтверждён статистически._

---

## 6. ФИНАЛЬНЫЙ ВЕРДИКТ

**Phase 1 завершена. Edge не подтверждён статистически.**

### Что проверено
- 87 экспериментов (5 гипотез × 3 пары × 2 ТФ + 2 LLM-гипотезы + grid search)
- 102 комбинации параметров (grid search)
- OOS-проверка 15m: PF 1.266, CI_low 0.669 → **не значимо**
- OOS-проверка 5m: PF 0.906, CI_low 0.619 → **edge нет**
- Multiple testing correction: Bonferroni p_adj 2.55 → **не значимо**
- Калибровка: VALIDATION_PENDING (система пропускает edge)

### Что это доказывает
1. **Лаборатория работает** — вердикт-логика отличает шум от edge
2. **Кандидат `vol_exp` на 15m** был статистическим шумом — на 5m развалился
3. **Multiple testing** предотвратил ложное срабатывание
4. **OOS-проверка** подтвердила: edge нет

### Следующие шаги
1. Phase 2: SMC Research (BOS/CHoCH/FVG/OB)
2. Phase 2: ML Research (LightGBM/XGBoost)
3. Phase 2: Multi-timeframe (15m + 5m)
4. Phase 3: Paper Trading (только после VALIDATED)

**Честный результат: ни одна стратегия не прошла все фильтры. Это правильный результат для первого цикла исследований.**
