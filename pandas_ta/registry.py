# -*- coding: utf-8 -*-
"""Decorator-based indicator registration and dynamic accessor binding."""
from dataclasses import dataclass
from functools import wraps
import importlib
import inspect
import pkgutil
from typing import Callable, Dict, List, Optional, Tuple

OHLCV_INPUT_NAMES: Tuple[str, ...] = ("open_", "open", "high", "low", "close", "volume")

DEFAULT_CATEGORIES: Tuple[str, ...] = (
    "candle",
    "cycle",
    "momentum",
    "overlap",
    "performance",
    "statistics",
    "trend",
    "volatility",
    "volume",
)


@dataclass(frozen=True)
class IndicatorSpec:
    """Metadata describing a registered technical indicator."""

    name: str
    func: Callable
    category: str
    inputs: Tuple[str, ...]
    in_study: bool = True


INDICATOR_REGISTRY: Dict[str, IndicatorSpec] = {}
CATEGORIES: Dict[str, List[str]] = {cat: [] for cat in DEFAULT_CATEGORIES}


def _infer_inputs(func: Callable) -> Tuple[str, ...]:
    """Infer leading OHLCV Series input parameter names from a function signature."""
    inferred: List[str] = []
    for param in inspect.signature(func).parameters.values():
        if param.kind in (
            inspect.Parameter.VAR_POSITIONAL,
            inspect.Parameter.VAR_KEYWORD,
        ):
            break
        if param.name in OHLCV_INPUT_NAMES and param.default is inspect.Parameter.empty:
            inferred.append(param.name)
        else:
            break
    return tuple(inferred)


def register_indicator(
    category: str,
    *,
    name: Optional[str] = None,
    inputs: Optional[Tuple[str, ...]] = None,
    in_study: bool = True,
) -> Callable[[Callable], Callable]:
    """Register a standalone indicator function and its DataFrame accessor metadata.

    Parameters:
        category: Category key (e.g. ``"momentum"``, ``"overlap"``).
        name: Optional registered name override. Defaults to ``func.__name__``.
        inputs: Explicit tuple of OHLCV Series parameter names to inject from
            ``df.ta._get_column(...)``. When omitted, leading required OHLCV
            parameters are inferred from the function signature.
        in_study: Whether to include the indicator in ``Category[category]``
            for ``df.ta.study()`` runs.
    """

    def decorator(func: Callable) -> Callable:
        ind_name = name or func.__name__
        ind_inputs = _infer_inputs(func) if inputs is None else tuple(inputs)
        spec = IndicatorSpec(
            name=ind_name,
            func=func,
            category=category,
            inputs=ind_inputs,
            in_study=in_study,
        )
        INDICATOR_REGISTRY[ind_name] = spec
        CATEGORIES.setdefault(category, [])
        if in_study and ind_name not in CATEGORIES[category]:
            CATEGORIES[category].append(ind_name)
            CATEGORIES[category].sort()
        func._ta_spec = spec  # type: ignore[attr-defined]
        return func

    return decorator


def discover_category(package_name: str, category: str) -> List[str]:
    """Import all submodules in a category package so decorators run."""
    pkg = importlib.import_module(package_name)
    pkg_path = getattr(pkg, "__path__", None)
    if pkg_path is not None:
        for modinfo in sorted(pkgutil.iter_modules(pkg_path), key=lambda m: m.name):
            if modinfo.name.startswith("_"):
                continue
            importlib.import_module(f"{package_name}.{modinfo.name}")

    return [
        spec.name
        for spec in sorted(INDICATOR_REGISTRY.values(), key=lambda s: s.name)
        if spec.category == category
    ]


def build_accessor_method(spec: IndicatorSpec) -> Callable:
    """Create an ``AnalysisIndicators`` wrapper mirroring ``spec.func``'s signature."""
    func = spec.func
    input_set = set(spec.inputs)
    orig_sig = inspect.signature(func)

    wrapper_params = [
        inspect.Parameter("self", inspect.Parameter.POSITIONAL_OR_KEYWORD)
    ]
    non_input_names: List[str] = []
    has_var_kw = False
    for param in orig_sig.parameters.values():
        if param.name in input_set:
            continue
        wrapper_params.append(param)
        if param.kind == inspect.Parameter.VAR_KEYWORD:
            has_var_kw = True
        elif param.kind in (
            inspect.Parameter.POSITIONAL_ONLY,
            inspect.Parameter.POSITIONAL_OR_KEYWORD,
        ):
            non_input_names.append(param.name)

    if not has_var_kw:
        wrapper_params.append(
            inspect.Parameter("kwargs", inspect.Parameter.VAR_KEYWORD)
        )

    wrapper_sig = orig_sig.replace(parameters=wrapper_params)

    allowed_kw = set(orig_sig.parameters.keys())

    @wraps(func)
    def method(self, *args, **kwargs):
        call_kwargs = dict(kwargs)
        for pos_name, pos_val in zip(non_input_names, args):
            call_kwargs[pos_name] = pos_val

        for inp in spec.inputs:
            col_key = inp.rstrip("_")
            if inp in call_kwargs:
                raw_col = call_kwargs.pop(inp)
            elif col_key in call_kwargs:
                raw_col = call_kwargs.pop(col_key)
            else:
                raw_col = col_key
            call_kwargs[inp] = self._get_column(raw_col)

        if not has_var_kw:
            call_kwargs = {k: v for k, v in call_kwargs.items() if k in allowed_kw}

        result = func(**call_kwargs)
        return self._post_process(result, **kwargs)

    method.__name__ = spec.name
    method.__qualname__ = f"AnalysisIndicators.{spec.name}"
    method.__signature__ = wrapper_sig
    return method


def attach_registered_indicators(cls: type, *, overwrite: bool = False) -> int:
    """Attach dynamically generated accessor methods for registered indicators.

    Explicitly defined methods on ``cls`` are preserved unless ``overwrite=True``.
    Returns the number of methods attached.
    """
    attached = 0
    for spec in INDICATOR_REGISTRY.values():
        if not spec.in_study:
            continue
        if not overwrite and spec.name in cls.__dict__:
            continue
        setattr(cls, spec.name, build_accessor_method(spec))
        attached += 1
    return attached
