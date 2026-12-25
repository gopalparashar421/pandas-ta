# -*- coding: utf-8 -*-
"""Regression suite for pandas 3.1+ compatibility, dynamic registration, and helpers."""
import os
import tempfile
import warnings

import numpy as np
import pandas as pd
import pytest

import pandas_ta as ta
from pandas_ta.ma import MA_REGISTRY, register_ma
from pandas_ta.registry import INDICATOR_REGISTRY, register_indicator
from pandas_ta.utils import apply_fill_method, finalize_indicator


@pytest.fixture(scope="module")
def ohlcv():
    rng = np.random.default_rng(42)
    n = 250
    idx = pd.date_range("2025-01-01", periods=n, freq="B")
    close = 100.0 + np.cumsum(rng.normal(0.05, 1.5, n))
    open_ = close + rng.normal(0, 0.5, n)
    high = np.maximum(open_, close) + np.abs(rng.normal(0, 0.8, n))
    low = np.minimum(open_, close) - np.abs(rng.normal(0, 0.8, n))
    volume = rng.integers(100_000, 1_000_000, n).astype(float)
    return pd.DataFrame(
        {"open": open_, "high": high, "low": low, "close": close, "volume": volume},
        index=idx,
    )


@pytest.fixture(scope="module")
def ohlcv_intraday(ohlcv):
    df = ohlcv.copy()
    df.index = pd.date_range("2025-01-01 09:30", periods=len(df), freq="5min")
    return df


def test_top_level_all_flat():
    assert all(isinstance(sym, str) for sym in ta.__all__)
    ns = {}
    exec("from pandas_ta import *", ns)
    assert "ema" in ns and "register_indicator" in ns


def test_all_registered_indicators_pass_without_pandas_warnings(ohlcv, ohlcv_intraday):
    all_inds = sorted({ind for inds in ta.Category.values() for ind in inds})
    assert len(all_inds) >= 160

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        for name in all_inds:
            target = ohlcv_intraday if name == "vwap" else ohlcv.copy()
            result = getattr(target.ta, name)()
            assert result is not None, f"{name} returned None"

    pd_warnings = [
        w for w in caught
        if "pandas" in w.category.__module__ or "Pandas" in w.category.__name__
    ]
    assert pd_warnings == [], f"Unexpected pandas warnings: {[str(w.message) for w in pd_warnings]}"


@pytest.mark.parametrize("anchor", ["D", "W", "M", "ME", "Q", "QE", "Y", "YE"])
def test_pivots_and_vwap_anchors(ohlcv, ohlcv_intraday, anchor):
    p = ta.pivots(ohlcv["open"], ohlcv["high"], ohlcv["low"], ohlcv["close"], anchor=anchor)
    assert p is not None and not p.empty
    v = ta.vwap(
        ohlcv_intraday["high"],
        ohlcv_intraday["low"],
        ohlcv_intraday["close"],
        ohlcv_intraday["volume"],
        anchor=anchor,
    )
    assert v is not None and not v.empty


def test_fill_method_and_finalize_helpers(ohlcv):
    s = pd.Series([np.nan, 1.0, np.nan, 2.0])
    assert apply_fill_method(s, "ffill").tolist()[2] == 1.0
    assert apply_fill_method(s, "bfill").tolist()[0] == 1.0
    with pytest.raises(ValueError, match="Unsupported fill_method"):
        apply_fill_method(s, "invalid")

    out = finalize_indicator(s, name="TEST", category="momentum", fillna=0.0)
    assert out.name == "TEST"
    assert out.category == "momentum"
    assert not out.isna().any()

    assert ta.tdfi(ohlcv["close"], fill_method="ffill") is not None
    assert ta.td_seq(ohlcv["close"], fill_method="ffill") is not None
    assert ohlcv.ta.ultimate_rsi(fill_method="ffill") is not None
    assert ohlcv.ta.adaptive_rsi(fill_method="ffill") is not None
    assert ohlcv.ta.cti(fillna=0) is not None
    assert ohlcv.ta.cdl_z(full=True) is not None


def test_vp_vwma_swings_and_numba_rolling(ohlcv):
    assert not ta.vp(ohlcv["close"], ohlcv["volume"], sort=False).empty
    assert not ta.vp(ohlcv["close"], ohlcv["volume"], sort=True).empty
    assert ohlcv.ta.vwma(length=10, mamode="sma") is not None
    assert ta.swings(ohlcv.copy()) is not None

    mad_res = ta.mad(ohlcv["close"], length=20)
    mad_ref = ohlcv["close"].rolling(20).apply(
        lambda x: np.fabs(x - x.mean()).mean(), raw=True
    )
    assert np.allclose(mad_res, mad_ref, equal_nan=True)

    cg_res = ta.cg(ohlcv["close"], length=10)
    w = np.arange(1, 11, dtype=float)
    cg_ref = -ohlcv["close"].rolling(10).apply(lambda x: np.dot(w, x), raw=True) / ohlcv["close"].rolling(10).sum()
    assert np.allclose(cg_res, cg_ref, equal_nan=True)


def test_ma_registry_and_zoneinfo():
    assert "ema" in MA_REGISTRY
    assert ta.ma() == list(MA_REGISTRY.keys())
    register_ma("test_double", lambda s, **kw: s * 2)
    try:
        res = ta.ma("test_double", pd.Series([1.0, 2.0]))
        assert res.tolist() == [2.0, 4.0]
    finally:
        MA_REGISTRY.pop("test_double", None)

    nse = ta.get_time("NSE", to_string=True)
    assert "." not in nse.split("NSE: ")[1].split(",")[0]


def test_decorator_custom_indicator_import(ohlcv):
    with tempfile.TemporaryDirectory() as tmp:
        ta.create_dir(tmp, verbose=False)
        mod_path = os.path.join(tmp, "overlap", "test_mid_custom.py")
        with open(mod_path, "w", encoding="utf-8") as f:
            f.write(
                "from pandas_ta.registry import register_indicator\n"
                "@register_indicator('overlap', in_study=False)\n"
                "def test_mid_custom(high, low, **kwargs):\n"
                "    s = (high + low) / 2\n"
                "    s.name = 'TEST_MID'\n"
                "    s.category = 'overlap'\n"
                "    return s\n"
            )
        ta.import_dir(tmp, verbose=False)
        assert "test_mid_custom" in INDICATOR_REGISTRY
        r = ohlcv.ta.test_mid_custom()
        assert r is not None and r.name == "TEST_MID"
