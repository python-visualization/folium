import datetime
import json
from decimal import Decimal

import numpy as np
import pandas as pd
import pytest
from branca.element import Element

from folium import JsCode
from folium.template import (
    Environment,
    Template,
    _to_escaped_json,
    escape_script_tags,
    tojavascript,
)


def test_tojavascript_with_jscode():
    js_code = JsCode("console.log('Hello, World!')")
    assert tojavascript(js_code) == "console.log('Hello, World!')"


def test_tojavascript_with_element():
    element = Element()
    assert tojavascript(element) == element.get_name()


def test_tojavascript_with_dict():
    dict_obj = {"key": "value"}
    assert tojavascript(dict_obj) == '{\n  "key": "value",\n}'


def test_tojavascript_with_dict_with_mixed_key_types():
    dict_obj = {"key": "value", 1: "another value", 3.14: "pi"}
    expected = '{\n  "key": "value",\n  1: "another value",\n  3.14: "pi",\n}'
    assert tojavascript(dict_obj) == expected


def test_tojavascript_with_list():
    list_obj = ["value1", "value2"]
    assert tojavascript(list_obj) == '[\n"value1",\n"value2",\n]'


def test_tojavascript_with_string():
    assert tojavascript("Hello, World!") == _to_escaped_json("Hello, World!")


def test_tojavascript_with_combined_elements():
    js_code = JsCode("console.log('Hello, World!')")
    element = Element()
    combined_dict = {
        "key": "value",
        "list": ["value1", "value2", element, js_code],
        "nested_dict": {"nested_key": "nested_value"},
    }
    result = tojavascript(combined_dict)
    expected_lines = [
        "{",
        '  "key": "value",',
        '  "list": [',
        '"value1",',
        '"value2",',
        element.get_name() + ",",
        "console.log('Hello, World!'),",
        "],",
        '  "nestedDict": {',
        '  "nestedKey": "nested_value",',
        "},",
        "}",
    ]
    for result_line, expected_line in zip(result.splitlines(), expected_lines):
        assert result_line == expected_line


def test_to_escaped_json():
    assert _to_escaped_json("hi<>&'") == '"hi\\u003c\\u003e\\u0026\\u0027"'


def test_environment_filter():
    env = Environment()
    assert "tojavascript" in env.filters


def test_template_environment_class():
    assert Template.environment_class == Environment


@pytest.mark.parametrize(
    "value, expected",
    [
        (np.int64(5), 5),
        (np.int32(-3), -3),
        (np.float32(0.5), 0.5),
        (np.bool_(True), True),
        (np.array([[1, 2], [3, 4]]), [[1, 2], [3, 4]]),
        ({"radius": np.int64(5)}, {"radius": 5}),
    ],
)
def test_to_escaped_json_numpy(value, expected):
    assert json.loads(_to_escaped_json(value)) == expected


@pytest.mark.parametrize(
    "value, expected",
    [
        (datetime.date(2020, 1, 2), "2020-01-02"),
        (datetime.datetime(2020, 1, 2, 3, 4, 5), "2020-01-02T03:04:05"),
        (datetime.time(3, 4, 5), "03:04:05"),
        (pd.Timestamp("2020-01-02 03:04:05"), "2020-01-02T03:04:05"),
        (pd.Timestamp("2020-01-02", tz="UTC"), "2020-01-02T00:00:00+00:00"),
    ],
)
def test_to_escaped_json_dates(value, expected):
    assert json.loads(_to_escaped_json(value)) == expected


@pytest.mark.parametrize(
    "unit, expected",
    [
        ("D", "2020-01-02"),
        ("s", "2020-01-02T03:04:05"),
        ("ms", "2020-01-02T03:04:05"),
        ("us", "2020-01-02T03:04:05"),
        ("ns", "2020-01-02T03:04:05"),
    ],
)
def test_to_escaped_json_numpy_dates(unit, expected):
    values = np.array(["2020-01-02T03:04:05", "NaT"], dtype=f"datetime64[{unit}]")
    assert json.loads(_to_escaped_json(values)) == [expected, None]
    assert json.loads(_to_escaped_json(list(values))) == [expected, None]
    template = Template("{{ values|tojson }}")
    assert json.loads(template.render(values=values)) == [expected, None]


def test_to_escaped_json_numpy_date_fractions():
    value = np.datetime64("1969-12-31T23:59:59.123456789", "ns")
    assert json.loads(_to_escaped_json(value)) == "1969-12-31T23:59:59.123456"


@pytest.mark.parametrize("missing", [pd.NA, pd.NaT])
def test_pandas_missing_values_render_as_null(missing):
    properties = {"value": missing, "label": "NaT"}
    expected = {"value": None, "label": "NaT"}
    assert json.loads(_to_escaped_json(properties)) == expected
    template = Template("{{ properties|tojson }}")
    assert json.loads(template.render(properties=properties)) == expected


def test_to_escaped_json_decimal():
    assert json.loads(_to_escaped_json({"radius": Decimal("5.5")})) == {"radius": 5.5}


def test_to_escaped_json_unsupported_type():
    with pytest.raises(TypeError, match="object is not JSON serializable"):
        _to_escaped_json(object())


def test_escape_script_tags():
    data = {"name": "</script></SCRIPT ><!--<b>&'"}
    result = escape_script_tags(json.dumps(data))
    assert "</script" not in result.lower()
    assert "<!--" not in result
    assert json.loads(result) == data


def test_tojavascript_with_numpy_values():
    result = tojavascript({"maxZoom": np.int64(18), "iconSize": np.array([20, 20])})
    assert '"maxZoom": 18' in result
    assert '"iconSize": [20, 20]' in result


def test_tojson_filter_with_numpy_values():
    template = Template("{{ value|tojson }}")
    result = template.render(value={"bounds": np.array([[1, 2], [3, 4]])})
    assert json.loads(result) == {"bounds": [[1, 2], [3, 4]]}


@pytest.mark.parametrize(
    "key,expected",
    [
        ('a"b', r'"a\"b"'),
        (r"a\b", r'"a\\b"'),
        ("a\nb", r'"a\nb"'),
        ("</script>", r'"\u003c/script\u003e"'),
    ],
)
def test_tojavascript_escapes_dict_keys(key, expected):
    assert tojavascript({key: 1}) == "{\n  " + expected + ": 1,\n}"
