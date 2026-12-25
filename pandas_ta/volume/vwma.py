# -*- coding: utf-8 -*-
from pandas import Series
from pandas_ta._typing import DictLike, Int
from pandas_ta.ma import ma
from pandas_ta.utils import v_offset, v_pos_default, v_series
from pandas_ta.registry import register_indicator



@register_indicator("volume")
def vwma(
    close: Series, volume: Series, length: Int = None,
    mamode: str = "ema", offset: Int = None, **kwargs: DictLike
) -> Series:
    """Volume Weighted Moving Average

    Computes a weighted average using price and volume.

    Sources:
        * [motivewave](https://www.motivewave.com/studies/volume_weighted_moving_average.htm)

    Parameters:
        close (Series): ```close``` Series
        volume (Series): ```volume``` Series
        length (int): The period. Default: ```10```
        offset (int): Post shift. Default: ```0```

    Other Parameters:
        fillna (value): ```pd.DataFrame.fillna(value)```

    Returns:
        (Series): 1 column
    """
    # Validate
    length = v_pos_default(length, 10)
    close = v_series(close, length)
    volume = v_series(volume, length)

    if close is None or volume is None:
        return

    offset = v_offset(offset)

    # Calculate
    pv = close * volume
    vwma = ma(mamode, pv, length=length) / ma(mamode, volume, length=length)

    # Offset
    if offset != 0:
        vwma = vwma.shift(offset)

    # Fill
    if "fillna" in kwargs:
        vwma.fillna(kwargs["fillna"], inplace=True)

    # Name and Category
    vwma.name = f"VWMA_{length}"
    vwma.category = "overlap"

    return vwma
