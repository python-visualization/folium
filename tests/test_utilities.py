import json

import numpy as np
import pandas as pd
import pytest

from folium import FeatureGroup, Map, Marker, Popup
from folium.utilities import (
    JsCode,
    _is_url,
    camelize,
    deep_copy,
    escape_backticks,
    escape_double_quotes,
    get_bounds,
    get_obj_in_upper_tree,
    if_pandas_df_convert_to_numpy,
    image_to_url,
    javascript_identifier_path_to_array_notation,
    mercator_transform,
    normalize_bounds_type,
    parse_font_size,
    parse_options,
    validate_location,
    validate_locations,
    validate_multi_locations,
)


@pytest.mark.parametrize(
    "location",
    [
        (5, 3),
        [5.0, 3.0],
        np.array([5, 3]),
        np.array([[5, 3]]),
        pd.Series([5, 3]),
        pd.Series([5, 3], index=["lat", "lon"]),
        pd.DataFrame([5, 3]),
        pd.DataFrame([[5, 3]]),
        ("5.0", "3.0"),
        ("5", "3"),
    ],
)
def test_validate_location(location):
    outcome = validate_location(location)
    assert outcome == [5.0, 3.0]


@pytest.mark.parametrize(
    "location",
    [
        None,
        [None, None],
        (),
        [0],
        ["hi"],
        "hi",
        "12",
        b"12",
        ("lat", "lon"),
        Marker,
        (Marker, Marker),
        (3.0, np.nan),
        (float("inf"), 3.0),
        (3.0, float("-inf")),
        {3.0, 5.0},
        {"lat": 5.0, "lon": 3.0},
        range(4),
        [0, 1, 2],
        [(0,), (1,)],
    ],
)
def test_validate_location_exceptions(location):
    """Test input that should raise an exception."""
    with pytest.raises((TypeError, ValueError)):
        validate_location(location)


@pytest.mark.parametrize(
    "locations",
    [
        [(0, 5), (1, 6), (2, 7)],
        [[0, 5], [1, 6], [2, 7]],
        np.array([[0, 5], [1, 6], [2, 7]]),
        pd.DataFrame([[0, 5], [1, 6], [2, 7]]),
    ],
)
def test_validate_locations(locations):
    outcome = validate_locations(locations)
    assert outcome == [[0.0, 5.0], [1.0, 6.0], [2.0, 7.0]]


@pytest.mark.parametrize("validator", [validate_locations, validate_multi_locations])
@pytest.mark.parametrize("count", [1, 3])
@pytest.mark.parametrize("iterator_type", [iter, lambda points: (p for p in points)])
def test_validate_locations_iterators(validator, count, iterator_type):
    points = [[i, i + 5] for i in range(count)]
    assert validator(iterator_type(points)) == points


@pytest.mark.parametrize("validator", [validate_locations, validate_multi_locations])
def test_validate_locations_empty_iterator(validator):
    with pytest.raises(ValueError, match="Locations is empty"):
        validator(iter([]))


@pytest.mark.parametrize(
    "locations",
    [
        [[(0, 5), (1, 6), (2, 7)], [(3, 8), (4, 9)]],
        [[("0", "5"), ("1", "6"), ("2", "7")], [("3", "8"), ("4", "9")]],
    ],
)
def test_validate_multi_locations(locations):
    outcome = validate_multi_locations(locations)
    assert outcome == [[[0, 5], [1, 6], [2, 7]], [[3, 8], [4, 9]]]


@pytest.mark.parametrize(
    "locations",
    [
        [("51", "13"), ("52", "14")],
        [("51.0", "13.0"), ("52.0", "14.0")],
    ],
)
def test_validate_multi_locations_numeric_strings(locations):
    assert validate_multi_locations(locations) == [[51, 13], [52, 14]]


@pytest.mark.parametrize("reverse", [False, True])
def test_validate_multi_locations_mixed_point_iterators(reverse):
    points = [(51, 13), iter([52, 14])]
    if reverse:
        points.reverse()
    expected = [[51, 13], [52, 14]]
    assert validate_multi_locations(points) == (expected[::-1] if reverse else expected)


@pytest.mark.parametrize("outer_iterator", [False, True])
def test_validate_multi_locations_iterators(outer_iterator):
    lines = [[[0, 5], [1, 6], [2, 7]], [[3, 8], [4, 9]]]
    locations = [iter(line) for line in lines]
    if outer_iterator:
        locations = iter(locations)
    assert validate_multi_locations(locations) == lines


@pytest.mark.parametrize(
    "locations",
    [
        None,
        [None, None],
        (),
        [0],
        ["hi"],
        "hi",
        ("lat", "lon"),
        Marker,
        (Marker, Marker),
        (3.0, np.nan),
        ("inf", 3.0),
        {3.0, 5.0},
        {"lat": 5.0, "lon": 3.0},
        range(4),
        [0, 1, 2],
        [(0,), (1,)],
    ],
)
def test_validate_locations_exceptions(locations):
    """Test input that should raise an exception."""
    with pytest.raises((TypeError, ValueError)):
        validate_locations(locations)


def test_if_pandas_df_convert_to_numpy():
    data = [[0, 5, "red"], [1, 6, "blue"], [2, 7, "something"]]
    df = pd.DataFrame(data, columns=["lat", "lng", "color"])
    res = if_pandas_df_convert_to_numpy(df)
    assert isinstance(res, np.ndarray)
    expected = np.array(data)
    assert all(
        [
            [all([i == j]) for i, j in zip(row1, row2)]
            for row1, row2 in zip(res, expected)
        ]
    )
    # Also check if it ignores things that are not Pandas DataFrame:
    assert if_pandas_df_convert_to_numpy(data) is data
    assert if_pandas_df_convert_to_numpy(expected) is expected


@pytest.mark.parametrize(
    "bounds, expected",
    [
        ([[1, 2], [3, 4]], [[1.0, 2.0], [3.0, 4.0]]),
        ([[None, 2], [3, None]], [[None, 2.0], [3.0, None]]),
        ([[1.1, 2.2], [3.3, 4.4]], [[1.1, 2.2], [3.3, 4.4]]),
        ([[None, None], [None, None]], [[None, None], [None, None]]),
        ([[0, -1], [-2, 3]], [[0.0, -1.0], [-2.0, 3.0]]),
    ],
)
def test_normalize_bounds_type(bounds, expected):
    assert normalize_bounds_type(bounds) == expected


@pytest.mark.parametrize("dtype", [np.int64, np.int32, np.float32])
def test_get_bounds_numpy_scalars(dtype):
    line = {
        "type": "LineString",
        "coordinates": [list(np.array(p, dtype=dtype)) for p in ([4, 52], [11, 48])],
    }
    assert get_bounds(line, lonlat=True) == [[48, 4], [52, 11]]


@pytest.mark.parametrize("dtype", [np.int64, np.float32])
def test_get_bounds_numpy_coordinate_arrays(dtype):
    line = np.array([[4, 52], [11, 48]], dtype=dtype)
    assert json.loads(json.dumps(get_bounds(line))) == [[4, 48], [11, 52]]
    geometry = {"type": "LineString", "coordinates": line}
    assert get_bounds(geometry, lonlat=True) == [[48, 4], [52, 11]]


def test_get_bounds_geometry_without_coordinates():
    # A geometry dict without coordinates has no points to bound, like a
    # feature whose geometry is None; it must not crash on the dict keys.
    assert get_bounds({"type": "Point"}, lonlat=True) == [[None, None], [None, None]]
    feature = {"type": "Feature", "geometry": {"type": "Point"}, "properties": {}}
    assert get_bounds(feature, lonlat=True) == [[None, None], [None, None]]


def test_mercator_transform_keeps_integer_dtype():
    # A uint8 image must stay uint8, otherwise write_png treats the result as
    # float data and stretches every channel to its maximum.
    data = np.full((4, 3, 4), (100, 50, 200, 255), dtype="uint8")
    out = mercator_transform(data, (40, 50))
    assert out.dtype == np.uint8
    np.testing.assert_array_equal(out, data)


def test_camelize():
    assert camelize("variable_name") == "variableName"
    assert camelize("variableName") == "variableName"
    assert camelize("name") == "name"
    assert camelize("very_long_variable_name") == "veryLongVariableName"


def test_deep_copy():
    m = Map()
    fg = FeatureGroup().add_to(m)
    Marker(location=(0, 0)).add_to(fg)
    m_copy = deep_copy(m)

    def check(item, item_copy):
        assert type(item) is type(item_copy)
        assert item._name == item_copy._name
        for attr in item.__dict__.keys():
            if not attr.startswith("_"):
                assert getattr(item, attr) == getattr(item_copy, attr)
        assert item is not item_copy
        assert item._id != item_copy._id
        for child, child_copy in zip(
            item._children.values(), item_copy._children.values()
        ):
            check(child, child_copy)

    check(m, m_copy)


def test_get_obj_in_upper_tree():
    m = Map()
    fg = FeatureGroup().add_to(m)
    marker = Marker(location=(0, 0)).add_to(fg)
    assert get_obj_in_upper_tree(marker, FeatureGroup) is fg
    assert get_obj_in_upper_tree(marker, Map) is m
    # The search should only go up, not down:
    with pytest.raises(ValueError):
        assert get_obj_in_upper_tree(fg, Marker)
    with pytest.raises(ValueError):
        assert get_obj_in_upper_tree(marker, Popup)


def test_parse_options():
    assert parse_options(thing=42) == {"thing": 42}
    assert parse_options(thing=None) == {}
    assert parse_options(long_thing=42) == {"longThing": 42}
    assert parse_options(thing=42, lst=[1, 2]) == {"thing": 42, "lst": [1, 2]}


@pytest.mark.parametrize(
    "url",
    [
        "https://example.com/img.png",
        "http://example.com/img.png",
        "ftp://example.com/img.png",
        "file:///t.jpg",
        "data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7",
    ],
)
def test_is_url(url):
    assert _is_url(url) is True


@pytest.mark.parametrize(
    "image",
    [
        [[0.0, 1.0], [1.0, 0.0]],
        [[[255, 0, 0], [0, 255, 0]], [[0, 0, 255], [255, 255, 255]]],
        ((0.0, 1.0), (1.0, 0.0)),
    ],
)
def test_image_to_url_array_like(image):
    url = image_to_url(image)
    assert url == image_to_url(np.array(image))
    assert url.startswith("data:image/png;base64,")


def test_image_to_url_url():
    url = "https://example.com/img.png"
    assert image_to_url(url) == url


def test_image_to_url_svg(tmp_path):
    path = tmp_path / "icon.svg"
    path.write_text('<svg xmlns="http://www.w3.org/2000/svg"/>')
    assert image_to_url(str(path)).startswith("data:image/svg+xml;base64,")
    assert image_to_url(path) == image_to_url(str(path))


@pytest.mark.parametrize(
    "text,result",
    [
        ("bla", "bla"),
        ("a`b", r"a\`b"),
        (r"a\b", r"a\\b"),
        ("${x}", r"\${x}"),
        ("$5 and {x}", "$5 and {x}"),
        (r"\${x}", r"\\\${x}"),
        ("<script>a</script>", r"<script>a<\/script>"),
        ("</SCRIPT></b>", r"<\/SCRIPT></b>"),
    ],
)
def test_escape_backticks(text, result):
    assert escape_backticks(text) == result


def test_escape_backticks_interpolate():
    assert escape_backticks("a`b ${lat}", interpolate=True) == r"a\`b ${lat}"


@pytest.mark.parametrize(
    "text,result",
    [
        ("bla", "bla"),
        ('bla"bla', r"bla\"bla"),
        ('"bla"bla"', r"\"bla\"bla\""),
    ],
)
def test_escape_double_quotes(text, result):
    assert escape_double_quotes(text) == result


@pytest.mark.parametrize(
    "text,result",
    [
        ("bla", '["bla"]'),
        ("obj-1.obj2", '["obj-1"]["obj2"]'),
        ('obj-1.obj"2', r'["obj-1"]["obj\"2"]'),
        (r"obj-1.obj\2", r'["obj-1"]["obj\\2"]'),
        ("obj-1.obj\\", r'["obj-1"]["obj\\"]'),
        ("obj-1.obj\n2", r'["obj-1"]["obj\n2"]'),
        ("obj-1.</script>", r'["obj-1"]["<\/script>"]'),
    ],
)
def test_javascript_identifier_path_to_array_notation(text, result):
    assert javascript_identifier_path_to_array_notation(text) == result


def test_js_code_init_str():
    js_code = JsCode("hi")
    assert isinstance(js_code, JsCode)
    assert isinstance(js_code.js_code, str)


def test_js_code_init_js_code():
    js_code = JsCode("hi")
    js_code_2 = JsCode(js_code)
    assert isinstance(js_code_2, JsCode)
    assert isinstance(js_code_2.js_code, str)


def test_js_code_without_params_is_not_formatted():
    js_code = JsCode("var x = 10 % 3; var y = '%(name)s';")
    assert js_code.js_code == "var x = 10 % 3; var y = '%(name)s';"


def test_js_code_params_element():
    m = Map()
    marker = Marker([0, 0]).add_to(m)
    js_code = JsCode("%(marker)s.openPopup();", marker=marker)
    assert js_code.js_code == f"{marker.get_name()}.openPopup();"
    assert str(js_code) == js_code.js_code


def test_js_code_params_js_code_and_plain_values():
    inner = JsCode("function(e) { return %(n)s; }", n=5)
    js_code = JsCode(
        "var f = %(func)s; var s = '%(text)s'; var p = 10 %% 3;",
        func=inner,
        text="hello",
    )
    assert js_code.js_code == (
        "var f = function(e) { return 5; }; var s = 'hello'; var p = 10 % 3;"
    )


def test_js_code_params_merged_when_wrapping_js_code():
    js_code = JsCode("%(a)s %(b)s", a=1, b=2)
    js_code_2 = JsCode(js_code, b=3)
    assert js_code_2.js_code == "1 3"
    assert js_code.js_code == "1 2"


def test_js_code_params_resolved_at_render_time():
    m = Map()
    marker = Marker([0, 0])
    js_code = JsCode("%(marker)s", marker=marker)
    marker._name = "SomethingElse"
    marker.add_to(m)
    assert js_code.js_code == marker.get_name()


def test_js_code_params_rendered_in_map():
    m = Map()
    marker = Marker([0, 0]).add_to(m)
    m.on(click=JsCode("function(e) { %(marker)s.openPopup(); }", marker=marker))
    html = m.get_root().render()
    assert f"{marker.get_name()}.openPopup();" in html


@pytest.mark.parametrize(
    "value,expected",
    [
        (10, "10px"),
        (12.5, "12.5px"),
        ("1rem", "1rem"),
        ("1em", "1em"),
    ],
)
def test_parse_font_size_valid(value, expected):
    assert parse_font_size(value) == expected


invalid_values = ["1", "1unit"]
expected_errors = "The font size must be expressed in rem, em, or px."


@pytest.mark.parametrize("value,error_message", zip(invalid_values, expected_errors))
def test_parse_font_size_invalid(value, error_message):
    with pytest.raises(ValueError, match=error_message):
        parse_font_size(value)


@pytest.mark.parametrize("origin", ["upper", "lower"])
@pytest.mark.parametrize("dtype", ["float64", "int16"])
def test_mercator_transform_keeps_mask(origin, dtype):
    # A raster with a nodata value, e.g. from `rasterio` with `masked=True`.
    raw = np.full((8, 3), 10, dtype=dtype)
    raw[3, 1] = -9999
    raw[:, 2] = -9999
    data = np.ma.masked_equal(raw, -9999)

    out = mercator_transform(data, (40, 60), origin=origin)

    assert out.dtype == dtype
    mask = np.ma.getmaskarray(out)[:, :, 0]
    assert not mask[:, 0].any()
    assert 1 <= mask[:, 1].sum() <= 2
    assert mask[:, 2].all()
    # The nodata value must not leak into the other pixels.
    np.testing.assert_array_equal(out.compressed(), 10)


@pytest.mark.parametrize("bounds", [(86, 89), (-89, -86), (40, 40), (50, 40)])
def test_mercator_transform_requires_visible_latitudes(bounds):
    with pytest.raises(ValueError, match="Latitude bounds"):
        mercator_transform(np.array([[1], [2], [3]]), bounds)


def test_mercator_transform_clips_bounds_beyond_mercator_limit():
    # Each row holds the latitude of its centre, from -89.5 (bottom) to 89.5.
    height = 180
    lats = np.linspace(-90, 90, height + 1)[:-1] + 0.5
    data = np.repeat(lats[:, None], 2, axis=1)

    out = mercator_transform(data, (-90, 90), origin="lower")

    # The output only covers the Web Mercator range, so every output row must
    # hold (up to interpolation, well within one 1 degree input pixel) the
    # latitude of its own centre: rows beyond +-85.05 are dropped, not
    # squeezed into the output.
    # Output row centres in Web Mercator y (degrees); +-85.05 maps to +-180.
    y = np.linspace(-180, 180, height + 1)[:-1] + 180 / height
    expected = np.degrees(np.arctan(np.sinh(np.radians(y))))
    np.testing.assert_allclose(out[:, 0, 0], expected, atol=0.05)


@pytest.mark.parametrize("origin", ["upper", "lower"])
@pytest.mark.parametrize("dtype", ["float64", "uint8", "int16"])
def test_mercator_transform_nearest_preserves_values(origin, dtype):
    # Discrete class values must not be blended into intermediate numbers.
    classes = np.array([1, 50, 100, 200], dtype=dtype)
    data = np.repeat(classes[:, None], 2, axis=1)

    nearest = mercator_transform(data, (0, 80), origin=origin, resampling="nearest")
    linear = mercator_transform(data, (0, 80), origin=origin, resampling="linear")

    assert nearest.dtype == dtype
    assert set(nearest.ravel()).issubset(set(classes))
    assert not set(linear.ravel()).issubset(set(classes))


@pytest.mark.parametrize("origin", ["upper", "lower"])
def test_mercator_transform_interpolates_in_source_pixels(origin):
    # Each pixel stores the latitude of its center. The output centers in
    # Web Mercator map back to 82.13, 76.48 and 66.92 degrees north.
    # The first is beyond the top source center, so it takes the edge value.
    data = np.array([[80.0], [72.0], [64.0]])
    expected = np.array([80.0, 76.48375298, 66.92356769])
    if origin == "lower":
        data = data[::-1]
        expected = expected[::-1]

    out = mercator_transform(data, (60, 84), origin=origin)

    np.testing.assert_allclose(out[:, 0, 0], expected)


@pytest.mark.parametrize("origin", ["upper", "lower"])
def test_mercator_transform_uses_source_row_boundaries(origin):
    # The middle output row maps to 76.48 degrees north, inside the
    # northernmost source row (76 to 84), even though it is closer to
    # the projected center of the middle row.
    data = np.ma.masked_equal([[1, -1], [2, 2], [3, 3]], -1)
    if origin == "lower":
        data = data[::-1]

    out = mercator_transform(data, (60, 84), origin=origin, resampling="nearest")
    assert out[1, 0, 0] == 1
    assert out.mask[1, 1, 0]

    linear = mercator_transform(data, (60, 84), origin=origin)
    assert linear.mask[1, 1, 0]


@pytest.mark.parametrize("origin", ["upper", "lower"])
def test_mercator_transform_nearest_keeps_mask(origin):
    raw = np.array([[10, -9999], [50, -9999], [100, -9999], [200, -9999]])
    data = np.ma.masked_equal(raw, -9999)

    out = mercator_transform(data, (0, 80), origin=origin, resampling="nearest")

    mask = np.ma.getmaskarray(out)[:, :, 0]
    assert not mask[:, 0].any()
    assert mask[:, 1].all()
    assert set(out.compressed()).issubset({10, 50, 100, 200})


def test_mercator_transform_nearest_preserves_rgba_colors():
    palette = np.array(
        [
            [255, 0, 0, 255],
            [0, 255, 0, 255],
            [0, 0, 255, 255],
            [255, 255, 0, 255],
        ],
        dtype=np.uint8,
    )
    data = np.repeat(palette[:, None, :], 2, axis=1)

    out = mercator_transform(data, (0, 80), resampling="nearest")

    assert out.dtype == np.uint8
    allowed = {tuple(color) for color in palette}
    output_colors = {tuple(row) for row in out.reshape(-1, 4)}
    assert output_colors.issubset(allowed)


def test_mercator_transform_invalid_resampling():
    data = np.zeros((4, 2))
    with pytest.raises(ValueError, match="Invalid resampling method"):
        mercator_transform(data, (0, 60), resampling="cubic")  # type: ignore[arg-type]
