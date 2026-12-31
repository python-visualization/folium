import datetime
import json
import re
from decimal import Decimal
from typing import Any

import jinja2
import numpy as np
from branca.element import Element

from folium.utilities import JsCode, TypeJsonValue, camelize, escape_backticks, pd


def tojavascript(obj: str | JsCode | dict | list | Element) -> str:
    if isinstance(obj, JsCode):
        return obj.js_code
    elif isinstance(obj, Element):
        return obj.get_name()
    elif isinstance(obj, dict):
        out = ["{\n"]
        for key, value in obj.items():
            if isinstance(key, str):
                out.append(f"  {_to_escaped_json(camelize(key))}: ")
            else:
                out.append(f"  {key}: ")
            out.append(tojavascript(value))
            out.append(",\n")
        out.append("}")
        return "".join(out)
    elif isinstance(obj, list):
        out = ["[\n"]
        for value in obj:
            out.append(tojavascript(value))
            out.append(",\n")
        out.append("]")
        return "".join(out)
    else:
        return _to_escaped_json(obj)


def _json_default(obj):
    """Convert values that ``json`` can't serialize, such as numpy ones, to Python ones.

    Dates, datetimes, times and ``pandas.Timestamp`` values become ISO 8601 strings.
    Missing pandas values (NA and NaT) become JSON null.
    Decimals, for example from a numeric database column, become floats.
    """
    if pd is not None and (obj is pd.NA or obj is pd.NaT):
        return None
    if isinstance(obj, (np.generic, np.ndarray)) and obj.dtype.kind == "M":
        # Python datetimes stop at microseconds, so for finer units numpy would
        # return integers instead of datetimes.
        if np.datetime_data(obj.dtype)[0] in ("ns", "ps", "fs", "as"):
            obj = obj.astype("datetime64[us]")
    if isinstance(obj, np.generic):
        return obj.item()
    if isinstance(obj, np.ndarray):
        return obj.tolist()
    if isinstance(obj, (datetime.date, datetime.time)):
        return obj.isoformat()
    if isinstance(obj, Decimal):
        return float(obj)
    raise TypeError(f"Object of type {type(obj).__name__} is not JSON serializable")


def _to_escaped_json(obj: TypeJsonValue) -> str:
    return (
        json.dumps(obj, default=_json_default)
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
        .replace("'", "\\u0027")
    )


def escape_script_tags(code: Any) -> str:
    """Keep text in Javascript code from ending the script element it is in.

    Only strings in the code can hold such text, and their values don't change.
    """
    code = re.sub("<(?=/script)", r"<\\", str(code), flags=re.IGNORECASE)
    return code.replace("<!--", r"<\u0021--")


def with_url_placeholders(options: dict[Any, Any], url: str) -> dict[Any, Any]:
    """Return options that also have the names of the placeholders in a tile URL.

    Leaflet fills in a placeholder like ``{access_token}`` with the option of that
    exact name. The `tojavascript` filter only camelizes string keys, so add those
    options a second time with a Javascript key.
    """
    placeholders = {
        JsCode(_to_escaped_json(key)): value
        for key, value in options.items()
        if isinstance(key, str)
        and camelize(key) != key
        and re.search(rf"{{ *{re.escape(key)} *}}", url)
    }
    return {**options, **placeholders}


class Environment(jinja2.Environment):
    def __init__(self, *args: Any, **kwargs: Any):
        super().__init__(*args, **kwargs)
        self.filters["tojavascript"] = tojavascript
        self.filters["escape_backticks"] = escape_backticks
        self.filters["escape_script_tags"] = escape_script_tags
        self.filters["with_url_placeholders"] = with_url_placeholders
        self.policies["json.dumps_kwargs"] = {
            **self.policies["json.dumps_kwargs"],
            "default": _json_default,
        }


class Template(jinja2.Template):
    environment_class = Environment
