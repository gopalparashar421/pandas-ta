# Changelog

All notable changes to this project will be documented in this file.

The format is based on Keep a Changelog, and project releases should follow semantic versioning with PEP 440 compatible Python package versions.

## [Unreleased]

### Added
- `EXCHANGE_ZONEINFO` IANA timezone mapping using stdlib `zoneinfo` (aligned with pandas 3.0 dropping `pytz`).
- `AnalysisIndicators.from_arrow()` helper wrapping pandas 3.0's Arrow PyCapsule `DataFrame.from_arrow()` interface for zero-copy interop with Polars, DuckDB, and PyArrow.

### Changed
- Upgraded minimum pandas requirement to `pandas>=3.1.2,<4` (tested with `pandas 3.1.2`, `numpy 2.5.5`, `numba 0.68.1`).
- Updated `get_time()` to compute DST-accurate exchange times via `zoneinfo.ZoneInfo` and `Timestamp.day_of_year`.
- Switched rolling `apply()` in `mad` and `cg` to `engine="numba"` (~25–30x faster warm execution for `mad`, ~5.8x faster for `cg` using existing `numba` dependency).
- Relaxed runtime dependency metadata to direct dependencies with compatible version ranges so pip and uv can resolve current pandas, numpy, numba, and tqdm releases.
- Updated the repository Python target to 3.14 while keeping published package support at Python 3.11+.

### Deprecated

### Removed

### Fixed
- Replaced removed pandas 3.0 APIs (`fillna(method=...)`, `interpolate(method="pad")`, `npNaN`) with `ffill()`/`bfill()` and `numpy.nan` across `cdl_z`, `cti`, `td_seq`, `tdfi`, `ultimate_rsi`, `adaptive_rsi`, `tsignals`, and `xsignals`.
- Removed deprecated `mode.copy_on_write` and `mode.chained_assignment` options in `core.py` and deprecated pandas 3.1 `inplace=True` (PDEP-8) on `dropna`, `drop`, `set_index`, and `sort_values`.
- Fixed deprecated `Timedelta(..., unit="d")` → `unit="D"` in `ichimoku` and `infer_freq` `BaseOffset` handling in `pivots`.
- Normalized `M`/`Q`/`Y` ↔ `ME`/`QE`/`YE` offset aliases for `pivots` (`resample`) and `vwap` (`to_period`).
- Fixed `np.array_split(df, width)` incompatibility in `vp` under NumPy 2.x / pandas 3.x.
- Fixed flattened `pandas_ta.__all__`, `vwma` `ma` import, `tdfi` `ma(name=...)` argument, `None`-default coercion in `adaptive_rsi`/`ultimate_rsi`, missing `ewma`/`ewma_vol` wrappers, and `trade_offset` typo in `core.py`.
- Added a module-level `pandas_ta.__version__` attribute sourced from installed package metadata.

### Security

Historical release entries can be added over time as the release process is formalized.