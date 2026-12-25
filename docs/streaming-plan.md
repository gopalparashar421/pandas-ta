# Streaming & Tick-Data Indicators — Architecture Plan

## 1. Problem Statement

Current `pandas-ta` indicators are built for **offline batch computation** over complete `pandas.Series` / `pandas.DataFrame` inputs. On live tick streams (WebSocket trades, exchange order-book feeds, Kafka topics), re-running a batch indicator on every incoming tick is **O(N) per tick** because each call:

1. Allocates new pandas objects and validates indices.
2. Re-runs full rolling/EWM passes over historical bars.
3. Re-materializes output columns even when only the latest value changed.

Even with Numba (`@njit`), pandas wrapper overhead dominates tick-level p99 latency.

## 2. Design Goals

- **Zero regression to batch API**: Existing `ta.<name>(series)` and `df.ta.<name>()` APIs remain unchanged.
- **O(1) / O(1) amortized updates**: Zero pandas object allocation on the hot path.
- **Exact batch-to-stream parity**: Streaming output must match offline batch output within floating-point tolerance (`np.allclose(..., equal_nan=True)`).
- **Seamless warm start**: Seed live indicator state directly from historical OHLCV DataFrames.
- **Crash recovery & sharding**: Explicit serializable state snapshots per symbol/indicator.
- **Nanosecond-safe timestamps**: Preserve explicit `datetime64[ns]` where exchange feeds require sub-microsecond ordering (pandas 3.0+ defaults to `us` resolution).

## 3. Proposed Package Layout

```text
pandas_ta/
  stream/
    __init__.py          # Public exports: StreamEngine, TickToBarAggregator, indicators
    protocol.py          # StreamingIndicator Protocol, Bar/Tick dataclasses
    primitives.py        # RingBuffer, MonotonicDeque, WelfordVariance, RollingSum
    aggregator.py        # TickToBarAggregator (time, tick, volume, dollar bars)
    engine.py            # Multi-indicator / multi-symbol fan-out pipeline
    overlap.py           # SMA, EMA, EWMA, RMA, WMA, HMA, ...
    momentum.py          # RSI, MACD, Stochastic, StochRSI, ROC, MOM, PPO, ...
    volatility.py        # TrueRange, ATR, BBands, KC, Donchian, EWMAVol, ...
    trend.py             # ADX, Supertrend, Aroon, PSAR, ...
    volume.py            # OBV, PVT, AD, VWAP (session-reset), MFI, ...
    kernels.py           # Optional shared @njit single-step kernels (batch + stream)
```

## 4. Core Protocol & State Model

```python
from dataclasses import dataclass
from typing import Any, Protocol


@dataclass(frozen=True, slots=True)
class Tick:
    ts_ns: int          # UTC epoch nanoseconds (avoids pandas 3.x us truncation)
    price: float
    size: float = 0.0


@dataclass(slots=True)
class Bar:
    ts_ns: int
    open: float
    high: float
    low: float
    close: float
    volume: float
    closed: bool = True


class StreamingIndicator(Protocol):
    @property
    def name(self) -> str: ...

    @property
    def ready(self) -> bool: ...

    @property
    def value(self) -> Any: ...

    def update(self, x: float | Bar) -> Any:
        """Advance state with one closed bar or scalar value (O(1) amortized)."""
        ...

    def preview(self, x: float | Bar) -> Any:
        """Compute hypothetical output for an open tick/bar without mutating state."""
        ...

    def reset(self) -> None: ...

    def get_state(self) -> dict[str, Any]: ...

    def load_state(self, state: dict[str, Any]) -> None: ...
```

### Intrabar Preview vs Bar Close

Bar-based indicators (`RSI`, `EMA`, `MACD`, `ATR`, `Supertrend`) must distinguish between:
- **`commit` / `update(closed_bar)`**: Advances internal state once per completed bar.
- **`preview(partial_bar)`**: Evaluates the formula against the forming bar using a read-only view of committed state so intrabar ticks never corrupt recursive state (e.g., Wilder smoothing).

`TickToBarAggregator` converts raw `Tick` events into forming/closed `Bar` events using configurable rules:
- Time bars (`1s`, `5s`, `1m`, `5m`, ...)
- Tick-count bars (every `N` trades)
- Volume bars (every `V` shares/contracts)
- Dollar/notional bars (every `$D` turnover)

## 5. Indicator Complexity Tiers

| Tier | Recurrence | Primitives | Example Indicators |
|---|---|---|---|
| **Tier 1** | Exact O(1) stateful | Scalar state, running sum, Welford variance, deque | `EMA`, `EWMA`, `RMA`, `SMA`, `Variance`/`Stdev`, `RSI`, `TrueRange`, `ATR`, `OBV`, `PVT`, `AD`, `VWAP` (session-reset), `ROC`, `MOM` |
| **Tier 2** | O(1) amortized window | Monotonic deque (min/max) | `Donchian`, `Stochastic`, `WillR`, `Aroon`, `ChandelierExit`, `UltimateRSI`, `Ichimoku` components |
| **Tier 3** | Composition of Tiers 1–2 | Indicator DAG / pipeline | `MACD` (`EMA - EMA` + signal), `BBands` (`SMA` + `Welford`), `KC`, `ADX`, `Supertrend`, `StochRSI`, `PPO`, `KVO` |
| **Tier 4** | Event-driven / non-causal | Session state or window buffer | `TickToBarAggregator`, anchored `Pivots`, session `VWAP` bands |

> **Note:** Inherently non-causal/repainting indicators (`zigzag`, centered `dpo`, `ichimoku` future span) should explicitly mark themselves as window-buffered or excluded from strict online streaming.

## 6. Dual Execution Strategy

1. **Single-symbol / low-complexity streams**: Pure Python with `slots=True` dataclasses and scalar floats (lowest call overhead, no NumPy array boxing).
2. **Multi-symbol high-throughput fan-out**: Contiguous NumPy state arrays updated in `@njit` kernels (`kernels.py`), reusing the repository's existing `numba>=0.64.0` dependency.
3. **Arrow / DataFrame bridge**: Batch warm-up accepts both pandas `DataFrame` (including zero-copy `AnalysisIndicators.from_arrow()`) and raw iterables.

## 7. Phased Rollout

### Phase 1 — Core Foundation
- Implement `pandas_ta/stream/protocol.py`, `primitives.py` (`RingBuffer`, `MonotonicDeque`, `WelfordVariance`), `aggregator.py`, and `engine.py`.
- Register streaming factories via a companion decorator or extension of `pandas_ta/registry.py`.
- Add unit tests for ring buffer wrap-around, monotonic deque eviction, Welford numerical stability, and bar aggregation edge cases.

### Phase 2 — Tier 1 & Top 25 Indicators
- Implement `SMA`, `EMA`, `EWMA`, `RMA`, `WMA`, `VWAP`, `RSI`, `MACD`, `ATR`, `TrueRange`, `BBands`, `Donchian`, `Stochastic`, `ADX`, `Supertrend`, `OBV`, `MFI`, `CCI`, `KC`, `EWMAVol`, `ROC`, `MOM`.
- Implement `seed_from_series()` / `from_ohlcv()` warm-start helpers.
- Add **batch-vs-stream parity tests** comparing offline `ta.<name>()` against bar-by-bar `stream.update()` on randomized and real-like OHLCV data (including NaN warmup behavior and session rollovers).

### Phase 3 — Shared Kernels & State Persistence
- Extract shared `@njit` step kernels for recursive indicators (`ema`, `rma`, `rsi`, `atr`, `supertrend`, `adaptive_rsi`, `adaptive_adx`) so batch loops and streaming steps share one formula.
- Add JSON/msgpack-friendly `get_state()` / `load_state()` round-trip tests.
- Add benchmark harness measuring ticks/sec and p50/p95/p99 latency vs batch recalculation.

### Phase 4 — Integration & Backlog Cleanup
- Provide optional async adapters (`asyncio.Queue`, callbacks) and example WebSocket/Kafka consumer scripts (no new required dependencies in `pyproject.toml`).
- Follow-up cleanups noted during the pandas 3.1 audit:
  - Resolve `pandas_ta/momentum/ust.py` calling undefined `ta.multi_rsi(...)`.
  - Align `zigzag` wrapper parameter names (`backtest` vs `retrace`/`last_extreme`).
  - Incrementally migrate the remaining `fillna`/`offset`/naming boilerplate across indicator modules to `pandas_ta.utils.finalize_indicator()`.
