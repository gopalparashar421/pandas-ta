# -*- coding: utf-8 -*-
from importlib.util import find_spec
from pandas_ta._typing import Dict, IntFloat, ListStr


Imports: Dict[str, bool] = {
    "talib": find_spec("talib") is not None,
    "vectorbt": find_spec("vectorbt") is not None,
    "yfinance": find_spec("yfinance") is not None,
}


from pandas_ta.registry import CATEGORIES as Category


CANDLE_AGG: Dict[str, str] = {
    "open": "first",
    "high": "max",
    "low": "min",
    "close": "last",
    "volume": "sum"
}


# https://www.worldtimezone.com/markets24.php
EXCHANGE_TZ: Dict[str, IntFloat] = {
    "NZSX": 12, "ASX": 11,
    "TSE": 9, "HKE": 8, "SSE": 8, "SGX": 8,
    "NSE": 5.5, "DIFX": 4, "RTS": 3,
    "JSE": 2, "FWB": 1, "LSE": 1,
    "BMF": -2, "NYSE": -4, "TSX": -4,
    "GENR": 0 # Generated Data
}

# IANA timezone identifiers (uses stdlib zoneinfo, DST-aware; default in pandas 3.0+)
EXCHANGE_ZONEINFO: Dict[str, str] = {
    "NZSX": "Pacific/Auckland", "ASX": "Australia/Sydney",
    "TSE": "Asia/Tokyo", "HKE": "Asia/Hong_Kong",
    "SSE": "Asia/Shanghai", "SGX": "Asia/Singapore",
    "NSE": "Asia/Kolkata", "DIFX": "Asia/Dubai", "RTS": "Europe/Moscow",
    "JSE": "Africa/Johannesburg", "FWB": "Europe/Berlin", "LSE": "Europe/London",
    "BMF": "America/Sao_Paulo", "NYSE": "America/New_York",
    "TSX": "America/Toronto", "GENR": "UTC",
}


RATE: Dict[str, IntFloat] = {
    "DAYS_PER_MONTH": 21,
    "MINUTES_PER_HOUR": 60,
    "MONTHS_PER_YEAR": 12,
    "QUARTERS_PER_YEAR": 4,
    "TRADING_DAYS_PER_YEAR": 252,  # Keep even
    "TRADING_HOURS_PER_DAY": 6.5,
    "WEEKS_PER_YEAR": 52,
    "YEARLY": 1,
}
