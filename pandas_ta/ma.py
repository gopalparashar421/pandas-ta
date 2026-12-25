# -*- coding: utf-8 -*-
from typing import Callable, Dict, List, Union
from pandas import Series
from pandas_ta._typing import DictLike
from pandas_ta.overlap.dema import dema
from pandas_ta.overlap.ema import ema
from pandas_ta.overlap.fwma import fwma
from pandas_ta.overlap.hma import hma
from pandas_ta.overlap.kalman import kfma
from pandas_ta.overlap.linreg import linreg
from pandas_ta.overlap.midpoint import midpoint
from pandas_ta.overlap.pwma import pwma
from pandas_ta.overlap.rma import rma
from pandas_ta.overlap.sinwma import sinwma
from pandas_ta.overlap.sma import sma
from pandas_ta.overlap.ssf import ssf
from pandas_ta.overlap.swma import swma
from pandas_ta.overlap.t3 import t3
from pandas_ta.overlap.tema import tema
from pandas_ta.overlap.trima import trima
from pandas_ta.overlap.vidya import vidya
from pandas_ta.overlap.wma import wma


MA_REGISTRY: Dict[str, Callable] = {
    "dema": dema,
    "ema": ema,
    "fwma": fwma,
    "hma": hma,
    "kfma": kfma,
    "linreg": linreg,
    "midpoint": midpoint,
    "pwma": pwma,
    "rma": rma,
    "sinwma": sinwma,
    "sma": sma,
    "ssf": ssf,
    "swma": swma,
    "t3": t3,
    "tema": tema,
    "trima": trima,
    "vidya": vidya,
    "wma": wma,
}


def register_ma(name: str, func: Callable) -> None:
    """Register a moving average callable under ``name`` (case-insensitive)."""
    MA_REGISTRY[name.lower()] = func


def ma(
    name: str = None, source: Series = None, **kwargs: DictLike
) -> Union[Series, List[str]]:
    """MA Selection Utility

    Available MAs: dema, ema, fwma, hma, kfma, linreg, midpoint, pwma, rma,
    sinwma, sma, ssf, swma, t3, tema, trima, vidya, wma.

    Parameters:
        name (str): One of the Available MAs. Default: "ema"
        source (Series): Input Series ```source```.

    Other Parameters:
        kwargs (**kwargs): Additional args for the MA.

    Returns:
        (Series | list[str]): Selected MA, or available MA names when both
            arguments are ``None``.
    """
    if name is None and source is None:
        return list(MA_REGISTRY.keys())
    key = name.lower() if isinstance(name, str) else "ema"
    fn = MA_REGISTRY.get(key, MA_REGISTRY["ema"])
    return fn(source, **kwargs)
