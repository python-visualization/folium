"""
Check that documented defaults match the signature defaults.

Several classes override a default inherited from ``Layer`` or from a sibling
class but keep the parameter description they were copied from, so the
docstring ends up stating the old default.  The boolean flags are compared
first, where the documented value is a plain ``True``/``False`` literal, which
is what makes the comparison unambiguous.  Numbers and strings are compared
after that, skipping the parameters whose signature default is ``None``,
because that often means the value is filled in later and the docstring states
the default the user ends up with.
"""

import inspect
import pkgutil
import re
from importlib import import_module

import pytest

import folium

FLAGS = ("overlay", "control", "show", "localize")

_MISSING = object()

# The literal after the word "default": a quoted string, None, True, False or a
# number.  Anything else, such as "default fill_opacity", is a description
# rather than a value and is left alone.
_LITERAL_DEFAULT = re.compile(
    r"^\s*(\w+)\s*:\s*[^\n]*?\bdefault[ =:]+"
    r"(?P<value>\"[^\"]*\"|'[^']*'|None|True|False|-?\d+(?:\.\d+)?)"
)


def _classes():
    modules = [folium]
    for mod in pkgutil.walk_packages(folium.__path__, folium.__name__ + "."):
        try:
            modules.append(import_module(mod.name))
        except ImportError:  # optional dependency
            continue
    seen = set()
    for module in modules:
        for _, obj in inspect.getmembers(module, inspect.isclass):
            if obj.__module__.startswith("folium.") and obj not in seen:
                seen.add(obj)
                yield obj


def _documented_default(obj, flag):
    for source in (obj.__init__.__doc__, obj.__doc__):
        if not source:
            continue
        match = re.search(
            rf"^\s*{flag}\s*:[^\n]*default[ =:]+(True|False)\b",
            source,
            re.MULTILINE,
        )
        if match:
            return match.group(1) == "True"
    return None


def _documented_literal_default(obj, name):
    for source in (obj.__init__.__doc__, obj.__doc__):
        if not source:
            continue
        for line in source.splitlines():
            match = _LITERAL_DEFAULT.match(line)
            if match is None or match.group(1) != name:
                continue
            value = match.group("value")
            if value[0] in "\"'":
                return value[1:-1]
            if value in ("True", "False", "None"):
                return {"True": True, "False": False, "None": None}[value]
            return float(value)
    return _MISSING


@pytest.mark.parametrize("cls", sorted(_classes(), key=lambda c: c.__qualname__))
def test_documented_boolean_defaults_match_signature(cls):
    try:
        signature = inspect.signature(cls.__init__)
    except (TypeError, ValueError):
        pytest.skip("no introspectable signature")
    for flag in FLAGS:
        parameter = signature.parameters.get(flag)
        if parameter is None or not isinstance(parameter.default, bool):
            continue
        documented = _documented_default(cls, flag)
        if documented is None:
            continue
        assert documented == parameter.default, (
            f"{cls.__qualname__}.{flag} is documented as default "
            f"{documented} but defaults to {parameter.default}"
        )


@pytest.mark.parametrize("cls", sorted(_classes(), key=lambda c: c.__qualname__))
def test_documented_number_and_string_defaults_match_signature(cls):
    try:
        signature = inspect.signature(cls.__init__)
    except (TypeError, ValueError):
        pytest.skip("no introspectable signature")
    for name, parameter in signature.parameters.items():
        default = parameter.default
        # `None` means "filled in later" for several parameters, such as the
        # zoom range of a tile layer, so the docstring states the effective
        # default there.  The boolean flags have their own check above.
        if default is None or isinstance(default, bool):
            continue
        if not isinstance(default, (int, float, str)):
            continue
        documented = _documented_literal_default(cls, name)
        if documented is _MISSING:
            continue
        assert type(documented) is type(default) or (
            isinstance(documented, float) and isinstance(default, (int, float))
        ), (
            f"{cls.__qualname__}.{name} is documented as default "
            f"{documented!r} but defaults to {default!r}"
        )
        if isinstance(documented, float) or isinstance(default, (int, float)):
            assert float(documented) == float(default), (
                f"{cls.__qualname__}.{name} is documented as default "
                f"{documented!r} but defaults to {default!r}"
            )
        else:
            assert documented == default, (
                f"{cls.__qualname__}.{name} is documented as default "
                f"{documented!r} but defaults to {default!r}"
            )


def test_the_check_can_actually_fail():
    """Guard against the check passing because it never reads anything."""

    class Example:
        """
        Parameters
        ----------
        overlay : bool, default False
            Doc and signature disagree on purpose.
        """

        def __init__(self, overlay: bool = True):
            pass

    assert _documented_default(Example, "overlay") is False
    assert inspect.signature(Example.__init__).parameters["overlay"].default is True


def test_the_number_and_string_check_can_actually_fail():
    """Guard against the second check passing because it never reads anything."""

    class Example:
        """
        Parameters
        ----------
        size : int, default 3
            Doc and signature disagree on purpose.
        label : str, default "a"
            Doc and signature disagree on purpose.
        """

        def __init__(self, size: int = 4, label: str = "b"):
            pass

    assert _documented_literal_default(Example, "size") == 3.0
    assert _documented_literal_default(Example, "label") == "a"
