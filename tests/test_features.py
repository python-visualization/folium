""" "
Folium Features Tests
---------------------

"""

import copy
import datetime
import json
import os
import warnings
from collections import OrderedDict
from decimal import Decimal

import numpy as np
import pandas as pd
import pytest
from branca.colormap import LinearColormap
from branca.element import Element
from branca.utilities import color_brewer

import folium
from folium import Choropleth, ClickForMarker, GeoJson, Map, Popup
from folium.elements import EventHandler
from folium.plugins import BeautifyIcon
from folium.utilities import JsCode


@pytest.mark.parametrize("geometry_type", ["Polygon", "MultiPolygon"])
def test_topojson_non_collection_geometry(geometry_type):
    """TopoJson supports objects that are not GeometryCollections."""
    style = {"color": "red"}
    topology = {
        "type": "Topology",
        "objects": {
            "shape": {
                "type": geometry_type,
                "arcs": [[0]] if geometry_type == "Polygon" else [[[0]]],
            }
        },
        "arcs": [[[0, 0], [1, 0], [0, 1], [-1, -1]]],
        "transform": {"scale": [1, 1], "translate": [0, 0]},
    }

    map_ = folium.Map()
    topojson = folium.TopoJson(
        topology, "objects.shape", style_function=lambda feature: style
    ).add_to(map_)

    map_.get_root().render()

    assert topojson.data["objects"]["shape"]["properties"]["style"] == style


def test_topojson_non_collection_geometry_without_type():
    """TopoJson does not require a type key to apply styles."""
    topology = {
        "type": "Topology",
        "objects": {"shape": {"arcs": [[0]]}},
        "arcs": [[[0, 0], [1, 0], [0, 1], [-1, -1]]],
        "transform": {"scale": [1, 1], "translate": [0, 0]},
    }

    topojson = folium.TopoJson(
        topology,
        "objects.shape",
        style_function=lambda feature: {"color": "red"},
    )

    topojson.style_data()

    assert topojson.data["objects"]["shape"]["properties"]["style"] == {"color": "red"}


@pytest.mark.parametrize(
    "properties", [{"name": "A"}, None, {"name": "A", "style": None}]
)
def test_topojson_style_does_not_change_input_data(properties):
    """Layers made from the same dict keep their own style."""
    topology = {
        "type": "Topology",
        "objects": {
            "shapes": {
                "type": "GeometryCollection",
                "geometries": [
                    {"type": "Polygon", "arcs": [[0]], "properties": properties}
                ],
            }
        },
        "arcs": [[[0, 0], [1, 0], [0, 1], [-1, -1]]],
        "transform": {"scale": [1, 1], "translate": [0, 0]},
    }
    original = copy.deepcopy(topology)

    map_ = folium.Map()
    red = folium.TopoJson(
        topology, "objects.shapes", style_function=lambda feature: {"fillColor": "red"}
    ).add_to(map_)
    blue = folium.TopoJson(
        topology, "objects.shapes", style_function=lambda feature: {"color": "blue"}
    ).add_to(map_)

    map_.get_root().render()

    def get_style(layer):
        return layer.data["objects"]["shapes"]["geometries"][0]["properties"]["style"]

    assert get_style(red) == {"fillColor": "red"}
    assert get_style(blue) == {"color": "blue"}
    assert topology == original


def test_topojson_highlight_function():
    """The highlight of each geometry is stored next to its style."""
    topology = {
        "type": "Topology",
        "objects": {
            "shapes": {
                "type": "GeometryCollection",
                "geometries": [
                    {"type": "Polygon", "arcs": [[0]], "properties": {"width": 3}},
                    {"type": "Polygon", "arcs": [[0]], "properties": {"width": 5}},
                ],
            }
        },
        "arcs": [[[0, 0], [1, 0], [0, 1], [-1, -1]]],
        "transform": {"scale": [1, 1], "translate": [0, 0]},
    }
    original = copy.deepcopy(topology)

    map_ = folium.Map()
    plain = folium.TopoJson(topology, "objects.shapes").add_to(map_)
    highlighted = folium.TopoJson(
        topology,
        "objects.shapes",
        highlight_function=lambda feature: {"weight": feature["properties"]["width"]},
    ).add_to(map_)

    out = map_.get_root().render()

    assert [g["properties"]["highlight"] for g in highlighted._get_geometries()] == [
        {"weight": 3},
        {"weight": 5},
    ]
    assert all("highlight" not in g["properties"] for g in plain._get_geometries())
    assert out.count("mouseover: function()") == 1
    assert topology == original


@pytest.mark.parametrize("highlight", [True, False])
def test_choropleth_topojson_highlight(highlight):
    """Choropleth passes `highlight` on when it uses a TopoJson layer."""
    topology = {
        "type": "Topology",
        "objects": {"shape": {"type": "Polygon", "arcs": [[0]]}},
        "arcs": [[[0, 0], [1, 0], [0, 1], [0, 0]]],
    }
    choropleth = folium.Choropleth(
        topology,
        topojson="objects.shape",
        line_weight=1,
        fill_opacity=0.5,
        highlight=highlight,
    ).add_to(folium.Map())

    choropleth.get_root().render()

    properties = choropleth.geojson.data["objects"]["shape"]["properties"]
    expected = {"weight": 3, "fillOpacity": 0.7} if highlight else None
    assert properties.get("highlight") == expected


@pytest.mark.parametrize(
    "geometries, transform",
    [
        (
            [
                {"type": "Point", "coordinates": [4.0, 50.0]},
                {"type": "MultiPoint", "coordinates": [[5.0, 51.0], [4.5, 50.5]]},
            ],
            None,
        ),
        (
            [
                {"type": "Point", "coordinates": [0, 0]},
                {"type": "MultiPoint", "coordinates": [[10, 10], [5, 5]]},
            ],
            {"scale": [0.1, 0.1], "translate": [4, 50]},
        ),
    ],
)
def test_topojson_get_bounds_points(geometries, transform):
    """Points have no arcs, but they still count for the bounds."""
    topology = {
        "type": "Topology",
        "objects": {"places": {"type": "GeometryCollection", "geometries": geometries}},
        "arcs": [],
    }
    if transform is not None:
        topology["transform"] = transform
    map_ = folium.Map()
    topojson = folium.TopoJson(topology, "objects.places").add_to(map_)

    assert topojson.get_bounds() == [[50.0, 4.0], [51.0, 5.0]]
    assert map_.get_bounds() == [[50.0, 4.0], [51.0, 5.0]]


@pytest.mark.parametrize("detail_type", [folium.GeoJsonPopup, folium.GeoJsonTooltip])
def test_topojson_non_collection_geometry_detail(detail_type):
    """TopoJson popup and tooltip fields support non-collection geometries."""
    topology = {
        "type": "Topology",
        "objects": {
            "shape": {
                "type": "Polygon",
                "arcs": [[0]],
                "properties": {"name": "A"},
            }
        },
        "arcs": [[[0, 0], [1, 0], [0, 1], [-1, -1]]],
        "transform": {"scale": [1, 1], "translate": [0, 0]},
    }

    map_ = folium.Map()
    topojson = folium.TopoJson(topology, "objects.shape").add_to(map_)
    detail_type(fields=["name"]).add_to(topojson)

    assert "name" in map_.get_root().render()


@pytest.mark.parametrize(
    "popup", [folium.GeoJsonPopup(fields=["name"]), Popup("hello"), "hello"]
)
def test_topojson_popup(popup):
    """TopoJson accepts a popup, like GeoJson does."""
    topology = {
        "type": "Topology",
        "objects": {
            "shape": {
                "type": "Polygon",
                "arcs": [[0]],
                "properties": {"name": "A"},
            }
        },
        "arcs": [[[0, 0], [1, 0], [0, 1], [-1, -1]]],
        "transform": {"scale": [1, 1], "translate": [0, 0]},
    }

    map_ = folium.Map()
    topojson = folium.TopoJson(topology, "objects.shape", popup=popup).add_to(map_)

    children = list(topojson._children.values())
    assert len(children) == 1
    assert isinstance(children[0], (folium.GeoJsonPopup, Popup))
    assert f"{topojson.get_name()}.bindPopup(" in map_.get_root().render()


@pytest.mark.parametrize(
    "popup", [folium.GeoJsonPopup(fields=["name"]), Popup("hello"), "hello"]
)
def test_geojson_popup(popup):
    """GeoJson accepts the same kinds of popup as TopoJson does."""
    feature = {
        "type": "Feature",
        "properties": {"name": "hello"},
        "geometry": {"type": "LineString", "coordinates": [[0, 0], [1, 1]]},
    }

    map_ = folium.Map()
    geojson = GeoJson(feature, popup=popup).add_to(map_)

    children = list(geojson._children.values())
    assert len(children) == 1
    assert isinstance(children[0], (folium.GeoJsonPopup, Popup))
    rendered = map_.get_root().render()
    assert f"{geojson.get_name()}.bindPopup(" in rendered
    if isinstance(children[0], Popup):
        assert ">hello</div>" in rendered


@pytest.mark.parametrize("as_filename", [False, True])
def test_topojson_from_str(as_filename):
    """TopoJson accepts a TopoJSON string or a filename, as documented."""
    path = os.path.join(os.path.dirname(__file__), "or_counties_topo.json")
    if as_filename:
        data = path
    else:
        with open(path) as f:
            data = f.read()

    map_ = folium.Map()
    topojson = folium.TopoJson(data, "objects.or_counties_geo").add_to(map_)
    map_.get_root().render()

    assert isinstance(topojson.data, dict)
    assert topojson.data["type"] == "Topology"
    assert topojson.get_bounds() is not None


def test_topojson_get_bounds_without_transform():
    """The arcs hold coordinates, not offsets, if there is no transform."""
    square = [[4.0, 50.0], [4.0, 51.0], [5.0, 51.0], [5.0, 50.0], [4.0, 50.0]]
    topology = {
        "type": "Topology",
        "objects": {"shape": {"type": "Polygon", "arcs": [[0]]}},
        "arcs": [square],
    }
    map_ = folium.Map()
    topojson = folium.TopoJson(topology, "objects.shape").add_to(map_)

    assert topojson.get_bounds() == [[50.0, 4.0], [51.0, 5.0]]
    assert map_.get_bounds() == [[50.0, 4.0], [51.0, 5.0]]


def test_topojson_get_bounds_from_dict_subclass():
    topology = OrderedDict(
        type="Topology",
        objects={"trail": {"type": "LineString", "arcs": [0]}},
        arcs=[[[4, 50], [5, 51]]],
    )

    topojson = folium.TopoJson(topology, "objects.trail")

    assert topojson.get_bounds() == [[50, 4], [51, 5]]


def test_topojson_get_bounds_with_transform():
    """The arcs hold scaled offsets if there is a transform."""
    topology = {
        "type": "Topology",
        "objects": {"shape": {"type": "Polygon", "arcs": [[0]]}},
        "arcs": [[[0, 0], [0, 10], [10, 0], [0, -10], [-10, 0]]],
        "transform": {"scale": [0.1, 0.1], "translate": [4, 50]},
    }

    topojson = folium.TopoJson(topology, "objects.shape")

    assert topojson.get_bounds() == [[50.0, 4.0], [51.0, 5.0]]


@pytest.mark.parametrize(
    "arc, transform",
    [
        ([[4, 50, 100], [5, 51, 200]], None),
        (
            [[2, 8, 100, 1], [2, -4, 200, 2]],
            {"scale": [0.5, 0.25], "translate": [3, 49]},
        ),
    ],
)
def test_topojson_get_bounds_extra_dimensions(arc, transform):
    """Only the first two coordinates contribute to bounds."""
    topology = {
        "type": "Topology",
        "objects": {"trail": {"type": "LineString", "arcs": [0]}},
        "arcs": [arc],
    }
    if transform is not None:
        topology["transform"] = transform
    original = copy.deepcopy(topology)
    map_ = folium.Map()
    topojson = folium.TopoJson(topology, "objects.trail").add_to(map_)

    assert topojson.get_bounds() == [[50, 4], [51, 5]]
    assert map_.get_bounds() == [[50, 4], [51, 5]]
    assert topology == original


@pytest.mark.parametrize("detail_type", [folium.GeoJsonPopup, folium.GeoJsonTooltip])
@pytest.mark.parametrize(
    "properties, fields",
    [({"name": "A"}, ["name"]), (None, [])],
    ids=["properties", "null-properties"],
)
def test_geojson_single_feature_detail(detail_type, properties, fields):
    """GeoJson popup and tooltip support a single Feature, not only collections."""
    feature = {
        "type": "Feature",
        "geometry": {"type": "Point", "coordinates": [0, 0]},
        "properties": properties,
    }

    map_ = folium.Map()
    geojson = folium.GeoJson(feature).add_to(map_)
    detail_type(fields=fields).add_to(geojson)

    rendered = map_.get_root().render()
    assert all(field in rendered for field in fields)


@pytest.mark.parametrize("detail_type", [folium.GeoJsonPopup, folium.GeoJsonTooltip])
def test_geojson_geometry_detail_unknown_field(detail_type):
    """A bare geometry has no properties, so any field is reported as missing."""
    map_ = folium.Map()
    geojson = folium.GeoJson({"type": "Point", "coordinates": [0, 0]}).add_to(map_)
    detail_type(fields=["name"]).add_to(geojson)

    with pytest.raises(AssertionError, match="The field name is not available"):
        map_.get_root().render()


def _layer_with_points(layer_type, properties):
    if layer_type is folium.TopoJson:
        points = [{"type": "Point", "coordinates": [0, 0]} for _ in properties]
        geometries = [{**p, "properties": q} for p, q in zip(points, properties)]
        collection = {"type": "GeometryCollection", "geometries": geometries}
        topology = {"type": "Topology", "objects": {"points": collection}, "arcs": []}
        return folium.TopoJson(topology, "objects.points")
    point = {"type": "Point", "coordinates": [0, 0]}
    features = [
        {"type": "Feature", "geometry": point, "properties": p} for p in properties
    ]
    return folium.GeoJson({"type": "FeatureCollection", "features": features})


@pytest.mark.parametrize("detail_type", [folium.GeoJsonPopup, folium.GeoJsonTooltip])
@pytest.mark.parametrize("layer_type", [folium.GeoJson, folium.TopoJson])
def test_detail_fields_of_later_features(layer_type, detail_type):
    """A field can be missing in the first feature."""
    map_ = folium.Map()
    layer = _layer_with_points(layer_type, [{"id": 1}, {"id": 2, "name": "B"}])
    detail_type(fields=["name"]).add_to(layer.add_to(map_))
    assert 'let fields = ["name"];' in map_.get_root().render()

    detail_type(fields=["nme"]).add_to(layer)
    with pytest.raises(AssertionError, match=r"Choose from: \('id', 'name'\)"):
        map_.get_root().render()


@pytest.mark.parametrize("detail_type", [folium.GeoJsonPopup, folium.GeoJsonTooltip])
@pytest.mark.parametrize("layer_type", [folium.GeoJson, folium.TopoJson])
def test_detail_fields_without_features(layer_type, detail_type):
    """An empty collection, e.g. an empty API response, is a valid layer."""
    map_ = folium.Map()
    layer = _layer_with_points(layer_type, []).add_to(map_)
    detail_type(fields=["name"]).add_to(layer)
    assert 'let fields = ["name"];' in map_.get_root().render()


@pytest.mark.parametrize("detail_type", [folium.GeoJsonPopup, folium.GeoJsonTooltip])
def test_geojson_detail_escapes_html(detail_type):
    """Property values and aliases are escaped before innerHTML."""
    feature = {
        "type": "Feature",
        "geometry": {"type": "Point", "coordinates": [0, 0]},
        "properties": {"name": '<img src=x onerror="alert(1)">'},
    }

    map_ = folium.Map()
    geojson = folium.GeoJson(feature).add_to(map_)
    detail_type(fields=["name"], aliases=["<b>Name</b>"]).add_to(geojson)

    rendered = map_.get_root().render()
    assert "escapeHtml(handleObject((layer.feature.properties || {})[v])" in rendered
    assert "\\u0026lt;b\\u0026gt;Name\\u0026lt;/b\\u0026gt;" in rendered
    assert "<b>Name</b>" not in rendered


def test_geojson_detail_numeric_aliases():
    """Numeric aliases, as passed by geopandas explore, are kept as-is."""
    detail = folium.GeoJsonTooltip(fields=["name"], aliases=[0])
    assert detail.aliases == [0]


@pytest.fixture
def tmpl():
    yield ("""
    <!DOCTYPE html>
    <html>
    <head>
    <meta http-equiv="content-type" content="text/html; charset=UTF-8" />
    </head>
    <body>
    </body>
    <script>
    </script>
    </html>
    """)  # noqa


# Root path variable
rootpath = os.path.abspath(os.path.dirname(__file__))


# Figure
def test_figure_creation():
    f = folium.Figure()
    assert isinstance(f, Element)

    bounds = f.get_bounds()
    assert bounds == [[None, None], [None, None]], bounds


def test_figure_rendering():
    f = folium.Figure()
    out = f.render()
    assert type(out) is str

    bounds = f.get_bounds()
    assert bounds == [[None, None], [None, None]], bounds


def test_figure_html(tmpl):
    f = folium.Figure()
    out = f.render()
    out = os.linesep.join([s.strip() for s in out.splitlines() if s.strip()])
    tmpl = os.linesep.join([s.strip() for s in tmpl.splitlines() if s.strip()])
    assert out == tmpl, "\n" + out + "\n" + "-" * 80 + "\n" + tmpl

    bounds = f.get_bounds()
    assert bounds == [[None, None], [None, None]], bounds


def test_figure_double_rendering():
    f = folium.Figure()
    out = f.render()
    out2 = f.render()
    assert out == out2

    bounds = f.get_bounds()
    assert bounds == [[None, None], [None, None]], bounds


def test_marker_popups():
    m = Map()
    folium.Marker([45, -180], popup="-180").add_to(m)
    folium.Marker([45, -120], popup=Popup("-120")).add_to(m)
    folium.RegularPolygonMarker([45, -60], popup="-60").add_to(m)
    folium.RegularPolygonMarker([45, 0], popup=Popup("0")).add_to(m)
    folium.CircleMarker([45, 60], popup="60").add_to(m)
    folium.CircleMarker([45, 120], popup=Popup("120")).add_to(m)
    folium.CircleMarker([45, 90], popup=Popup("90"), weight=0).add_to(m)
    m._repr_html_()

    bounds = m.get_bounds()
    assert bounds == [[45, -180], [45, 120]], bounds


# DivIcon.
def test_divicon():
    html = """<svg height="100" width="100">
              <circle cx="50" cy="50" r="40" stroke="black" stroke-width="3" fill="red" />
              </svg>"""  # noqa
    div = folium.DivIcon(html=html)
    assert isinstance(div, Element)
    assert div.options["class_name"] == "empty"
    assert div.options["html"] == html


# ColorLine.
def test_color_line():
    m = Map([22.5, 22.5], zoom_start=3)
    color_line = folium.ColorLine(
        [[0, 0], [0, 45], [45, 45], [45, 0], [0, 0]],
        [0, 1, 2, 3],
        colormap=["b", "g", "y", "r"],
        nb_steps=4,
        weight=10,
        opacity=1,
    )
    m.add_child(color_line)
    m._repr_html_()


@pytest.mark.parametrize("colormap", [None, ["b", "g", "y", "r"]])
def test_color_line_colors_generator(colormap):
    positions = [[0, 0], [0, 45], [45, 45], [45, 0], [0, 0]]
    values = [0, 1, 2, 3]
    expected = folium.ColorLine(positions, list(values), colormap=colormap, nb_steps=4)
    result = folium.ColorLine(
        positions, (v for v in values), colormap=colormap, nb_steps=4
    )

    def segments(color_line):
        return [
            (c.options["color"], c.locations) for c in color_line._children.values()
        ]

    assert segments(result)
    assert segments(result) == segments(expected)


@pytest.mark.parametrize("colormap", [None, ["green", "red"]])
def test_color_line_with_single_pass_colors(colormap):
    positions = [(0, 0), (0, 45), (45, 45)]
    values = [0, 1]
    expected = folium.ColorLine(positions, values, colormap=colormap)
    actual = folium.ColorLine(positions, iter(values), colormap=colormap)

    expected_segments = [
        (line.locations, line.options["color"]) for line in expected._children.values()
    ]
    actual_segments = [
        (line.locations, line.options["color"]) for line in actual._children.values()
    ]
    assert len(actual_segments) == 2
    assert actual_segments == expected_segments


def test_color_line_default_weight_and_opacity():
    color_line = folium.ColorLine([[0, 0], [0, 45], [45, 45]], [0, 1])
    for polyline in color_line._children.values():
        assert polyline.options["weight"] == 2
        assert polyline.options["opacity"] == 1


@pytest.mark.parametrize("missing", [None, float("nan"), pd.NA])
@pytest.mark.parametrize("position", [0, 1, 3])
@pytest.mark.parametrize(
    "colormap", [None, LinearColormap(["green", "red"], vmin=1, vmax=3)]
)
def test_color_line_leaves_out_missing_values(missing, position, colormap):
    def segment_colors(positions, values):
        color_line = folium.ColorLine(positions, values, colormap=colormap)
        return {
            segment[0][1]: line.options["color"]
            for line in color_line._children.values()
            for segment in line.locations
        }

    values = [1, 2, 3]
    values.insert(position, missing)
    actual = segment_colors([[0, i] for i in range(5)], values)

    # The other segments keep the colors they have without the missing value.
    expected = segment_colors([[0, i] for i in range(4)], [1, 2, 3])
    assert len(set(expected.values())) == 3
    assert actual == {i if i < position else i + 1: c for i, c in expected.items()}


@pytest.mark.parametrize("missing", [None, float("nan"), pd.NA])
def test_color_line_with_only_missing_values(missing):
    color_line = folium.ColorLine([[0, 0], [0, 1], [0, 2]], [missing, missing])
    assert not color_line._children
    color_line.add_to(folium.Map()).get_root().render()


@pytest.fixture
def vegalite_spec(version):
    file_version = "v1" if version == 1 else "vlater"
    file = os.path.join(rootpath, "vegalite_data", f"vegalite_{file_version}.json")

    if not os.path.exists(file):
        raise FileNotFoundError(f"The vegalite data {file} does not exist.")

    with open(file) as f:
        spec = json.load(f)

    if version is None or "$schema" in spec:
        return spec

    # Sample versions that might show up
    schema_version = {2: "v2.6.0", 3: "v3.6.0", 4: "v4.6.0", 5: "v5.1.0"}[version]
    spec["$schema"] = f"https://vega.github.io/schema/vega-lite/{schema_version}.json"

    return spec


@pytest.mark.parametrize("version", [1, 2, 3, 4, 5, None])
def test_vegalite_major_version(vegalite_spec, version):
    vegalite = folium.features.VegaLite(vegalite_spec)

    if version is None:
        assert vegalite.vegalite_major_version is None
    else:
        assert vegalite.vegalite_major_version == version


# GeoJsonTooltip GeometryCollection
def test_geojson_tooltip():
    m = folium.Map([30.5, -97.5], zoom_start=10)
    folium.GeoJson(
        os.path.join(rootpath, "kuntarajat.geojson"),
        tooltip=folium.GeoJsonTooltip(fields=["code", "name"]),
    ).add_to(m)
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        m._repr_html_()
        assert issubclass(
            w[-1].category, UserWarning
        ), "GeoJsonTooltip GeometryCollection test failed."


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig"])
def test_geojson_from_utf8_file(tmp_path, encoding):
    data = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {"name": "東京都", "alt": "Hämeenlinna"},
                "geometry": {"type": "Point", "coordinates": [139.69, 35.69]},
            }
        ],
    }
    path = tmp_path / "data.geojson"
    path.write_text(json.dumps(data, ensure_ascii=False), encoding=encoding)

    assert GeoJson(str(path)).data == data


@pytest.mark.parametrize("embed", [True, False])
def test_geojson_from_path_object(tmp_path, embed):
    data = {"type": "Point", "coordinates": [139.69, 35.69]}
    path = tmp_path / "data.geojson"
    path.write_text(json.dumps(data), encoding="utf-8")

    geojson = GeoJson(path, embed=embed)

    assert geojson.data == data
    assert geojson.embed == embed
    if not embed:
        assert geojson.embed_link == str(path)


def test_topojson_from_path_object(tmp_path):
    data = {
        "type": "Topology",
        "objects": {"shape": {"type": "LineString", "arcs": [0]}},
        "arcs": [[[0, 0], [2, 1]]],
    }
    path = tmp_path / "data.json"
    path.write_text(json.dumps(data), encoding="utf-8")

    topojson = folium.TopoJson(path, "objects.shape")

    assert topojson.data == data
    assert topojson.get_bounds() == [[0, 0], [1, 2]]


@pytest.mark.parametrize("mode", ["r", "rb"])
def test_geojson_from_open_file(tmp_path, mode):
    data = {"type": "Point", "coordinates": [139.69, 35.69]}
    path = tmp_path / "data.geojson"
    path.write_text(json.dumps(data), encoding="utf-8")

    with open(path, mode) as f:
        geojson = GeoJson(f, embed=False)

    # the data is embedded, because there is no link to load it from
    assert geojson.embed
    assert geojson.data == data


def test_click_for_marker_keeps_lat_lng_placeholders():
    m = Map()
    click = ClickForMarker("<b>Lat:</b> ${lat}<br /><b>Lon:</b> ${lng}").add_to(m)
    rendered = click._template.module.script(this=click, kwargs={})
    assert "`<b>Lat:</b> ${lat}<br /><b>Lon:</b> ${lng}`" in rendered


# GeoJsonMarker type validation.
def test_geojson_marker():
    m = folium.Map([30.4, -97.5], zoom_start=10)
    with pytest.raises(TypeError):
        folium.GeoJson(
            os.path.join(rootpath, "subwaystations.geojson"), marker=ClickForMarker()
        ).add_to(m)


def _render_geojson_with_icon(icon):
    data = {"type": "Point", "coordinates": [0, 0]}
    m = folium.Map()
    folium.GeoJson(data, marker=folium.Marker(icon=icon)).add_to(m)
    return m.get_root().render()


def test_geojson_marker_with_hex_color_icon():
    """The style that colors the pin is added, like for a regular marker."""
    html = _render_geojson_with_icon(folium.Icon(color="#00A6A6"))
    assert '"markerColor": "00A6A6"' in html
    assert ".awesome-marker-icon-00A6A6::before {" in html


def test_geojson_marker_with_beautify_icon():
    """The plugin is loaded and its icon class is used."""
    html = _render_geojson_with_icon(BeautifyIcon(icon="plane"))
    assert "new L.BeautifyIcon.Icon(iconOptions)" in html
    for _, url in BeautifyIcon.default_js + BeautifyIcon.default_css:
        assert url in html


def test_geojson_generated_ids_are_local_to_the_layer():
    feature = {
        "type": "Feature",
        "properties": None,
        "geometry": {"type": "Point", "coordinates": [0, 0]},
    }
    data = {
        "type": "FeatureCollection",
        "features": [feature, feature, dict(feature, id="original")],
        "name": "stations",
    }
    original = copy.deepcopy(data)
    unstyled = GeoJson(data)
    layer = GeoJson(data, style_function=lambda f: {"color": "blue"})

    assert data == unstyled.data == original
    assert layer.data["name"] == "stations"
    assert [f["id"] for f in layer.data["features"]] == ["0", "1", "2"]
    assert layer.data["features"][0]["geometry"] is feature["geometry"]
    assert layer.find_identifier() == "feature.id"


def test_geojson_external_float_properties_for_style_and_highlight(tmp_path):
    data = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {"tag": ["shared"], "mile post": mile},
                "geometry": {"type": "Point", "coordinates": [mile, 0]},
            }
            for mile in (0.25, 0.75)
        ],
    }
    path = tmp_path / "stations.geojson"
    path.write_text(json.dumps(data), encoding="utf-8")
    m = Map()
    layer = GeoJson(
        str(path),
        embed=False,
        style_function=lambda f: {"weight": f["properties"]["mile post"]},
        highlight_function=lambda f: {"radius": f["properties"]["mile post"]},
    ).add_to(m)

    rendered = m.get_root().render()
    assert layer.data == data
    assert rendered.count('switch(feature.properties["mile post"])') == 2
    assert rendered.count("case 0.25:") == 2
    assert layer.style_map['{"weight": 0.25}'] == [0.25]
    assert layer.highlight_map['{"radius": 0.25}'] == [0.25]


@pytest.mark.parametrize(
    "first", [None, [], {}, 1.0, float("nan"), float("inf"), 10**400]
)
def test_geojson_skips_unusable_identifier_candidates(first):
    data = {
        "type": "FeatureCollection",
        "features": [
            {"type": "Feature", "id": first, "properties": {"x": first, "label": "a"}},
            {"type": "Feature", "id": 1, "properties": {"x": 1, "label": "b"}},
        ],
    }
    assert GeoJson(data).find_identifier() == "feature.properties.label"


def test_geojson_distinguishes_large_ids_without_changing_callback_input():
    # Adjacent Python ints can be the same Number in a JavaScript switch.
    first = 2**53
    data = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "id": first + i,
                "_folium_id": "existing",
                "properties": None,
                "geometry": {"type": "Point", "coordinates": [i, 0]},
            }
            for i in range(2)
        ],
    }
    m = Map()
    layer = GeoJson(
        data,
        style_function=lambda f: {"weight": f["id"] - first},
        highlight_function=lambda f: {"radius": f["id"] - first},
    ).add_to(m)

    rendered = m.get_root().render()
    assert rendered.count("switch(feature._folium_id_)") == 2
    assert layer.style_map['{"weight": 0}'] == ["0"]
    assert layer.highlight_map['{"radius": 0}'] == ["0"]
    assert layer.find_identifier() == layer.feature_identifier
    assert [f["id"] for f in layer.data["features"]] == [first, first + 1]
    assert all(f["_folium_id"] == "existing" for f in layer.data["features"])
    assert all("_folium_id_" not in f for f in data["features"])


def test_geojson_skips_keys_that_collide_in_javascript(tmp_path):
    data = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "id": 2**53 + i,
                "properties": {"n": 2**53 + i, "label": str(i)},
                "geometry": None,
            }
            for i in range(2)
        ],
    }
    layer = GeoJson(data)
    assert layer.find_identifier() == "feature.properties.label"

    for feature in data["features"]:
        del feature["properties"]["label"]
    path = tmp_path / "large.geojson"
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError, match="no unique identifier"):
        GeoJson(str(path), embed=False, style_function=lambda f: {"weight": 1})


def test_geojson_find_identifier():
    def _create(*properties):
        return {
            "type": "FeatureCollection",
            "features": [
                {"type": "Feature", "properties": item} for item in properties
            ],
        }

    def _assert_id_got_added(data):
        _geojson = GeoJson(data)
        assert _geojson.find_identifier() == "feature.id"
        assert _geojson.data["features"][0]["id"] == "0"

    def _assert_ids_are_kept(data):
        ids = [feature.get("id") for feature in data["features"]]
        _geojson = GeoJson(data)
        assert _geojson.find_identifier() == "feature._folium_id"
        features = _geojson.data["features"]
        assert [feature.get("id") for feature in features] == ids
        assert [feature["_folium_id"] for feature in features] == ["0", "1"]

    data_with_id = _create(None, None)
    data_with_id["features"][0]["id"] = "this-is-an-id"
    data_with_id["features"][1]["id"] = "this-is-another-id"
    geojson = GeoJson(data_with_id)
    assert geojson.find_identifier() == "feature.id"
    assert geojson.data["features"][0]["id"] == "this-is-an-id"

    data_with_unique_properties = _create(
        {"property_key": "some-value"},
        {"property_key": "another-value"},
    )
    geojson = GeoJson(data_with_unique_properties)
    assert geojson.find_identifier() == "feature.properties.property_key"

    # Keys that aren't valid Javascript identifiers need bracket notation.
    data_with_unique_properties = _create(
        {"property-key": "some-value"},
        {"property-key": "another-value"},
    )
    geojson = GeoJson(data_with_unique_properties)
    assert geojson.find_identifier() == 'feature.properties["property-key"]'

    data_with_unique_properties = _create(
        {"property-key": 42},
        {"property-key": 43},
        {"property-key": "or a string"},
    )
    geojson = GeoJson(data_with_unique_properties)
    assert geojson.find_identifier() == 'feature.properties["property-key"]'

    # Ids that are not unique are kept, and another field is added.
    data_with_identical_ids = _create(None, None)
    data_with_identical_ids["features"][0]["id"] = "identical-ids"
    data_with_identical_ids["features"][1]["id"] = "identical-ids"
    _assert_ids_are_kept(data_with_identical_ids)

    # The test cases below have no unique property and not every feature
    # has an id, so an id will be added to the data.

    data_with_some_missing_ids = _create(None, None)
    data_with_some_missing_ids["features"][0]["id"] = "this-is-an-id"
    # the second feature doesn't have an id
    _assert_id_got_added(data_with_some_missing_ids)

    data_with_identical_properties = _create(
        {"property-key": "identical-value"},
        {"property-key": "identical-value"},
    )
    _assert_id_got_added(data_with_identical_properties)

    data_bare = _create(None)
    _assert_id_got_added(data_bare)

    data_empty_dict = _create({})
    _assert_id_got_added(data_empty_dict)

    data_without_properties = _create(None)
    del data_without_properties["features"][0]["properties"]
    _assert_id_got_added(data_without_properties)

    data_some_without_properties = _create({"key": "value"}, "will be deleted")
    # the first feature has properties, but the second doesn't
    del data_some_without_properties["features"][1]["properties"]
    _assert_id_got_added(data_some_without_properties)

    data_with_nested_properties = _create(
        {
            "summary": {"distance": 343.2},
            "way_points": [3, 5],
        }
    )
    _assert_id_got_added(data_with_nested_properties)

    data_with_incompatible_properties = _create(
        {
            "summary": {"distances": [0, 6], "durations": None},
            "way_points": [3, 5],
        }
    )
    _assert_id_got_added(data_with_incompatible_properties)

    data_loose_geometry = {
        "type": "LineString",
        "coordinates": [
            [3.961389, 43.583333],
            [3.968056, 43.580833],
            [3.974722, 43.578333],
            [3.986389, 43.575278],
            [3.998333, 43.5725],
            [4.163333, 43.530556],
        ],
    }
    geojson = GeoJson(data_loose_geometry)
    geojson.convert_to_feature_collection()
    assert geojson.find_identifier() == "feature.id"
    assert geojson.data["features"][0]["id"] == "0"


@pytest.mark.parametrize("key", ["Time (UTC)", "@id", "osm.id"])
def test_geojson_style_identifier_with_special_characters(key):
    """Assert #1782 is fixed"""
    m = Map()
    data = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {key: time},
                "geometry": {"type": "Point", "coordinates": [0, 0]},
            }
            for time in ["10:00", "11:00", "12:00"]
        ],
    }
    geojson = GeoJson(
        data,
        style_function=lambda x: {
            "color": "red" if x["properties"][key] == "10:00" else "blue"
        },
    ).add_to(m)
    rendered = m.get_root().render()
    assert f"switch(feature.properties[{json.dumps(key)}])" in rendered
    assert geojson.style_map == {
        '{"color": "red"}': ["10:00"],
        "default": '{"color": "blue"}',
    }


@pytest.mark.parametrize(
    "ids, red_id", [((1, 2, "1"), "1"), ((1, 2, 9), 9), (("0", "1"), "0")]
)
def test_geojson_default_style_by_feature_count(ids, red_id):
    """Select the largest group, preferring the last group in a tie."""
    data = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "id": fid,
                "properties": {},
                "geometry": {"type": "Point", "coordinates": [i, 0]},
            }
            for i, fid in enumerate(ids)
        ],
    }
    m = Map()
    layer = GeoJson(
        data,
        style_function=lambda f: {"color": "red" if f["id"] == red_id else "blue"},
        highlight_function=lambda f: {"weight": 5 if f["id"] == red_id else 1},
    ).add_to(m)
    rendered = m.get_root().render()

    assert layer.style_map == {
        '{"color": "red"}': [red_id],
        "default": '{"color": "blue"}',
    }
    assert layer.highlight_map == {
        '{"weight": 5}': [red_id],
        "default": '{"weight": 1}',
    }
    assert f"case {json.dumps(red_id)}:" in rendered


def test_geojson_empty_features_with_styling():
    # test we don't fail style function validation when there are no features
    m = Map()
    data = {"type": "FeatureCollection", "features": []}
    GeoJson(data, style_function=lambda x: {}).add_to(m)
    m.get_root().render()


def test_geojson_null_properties_default_style():
    """Without a style_function, features with null properties must not crash.

    RFC 7946 allows "properties": null. The default style callback used to
    read feature.properties.style directly, which throws in the browser.
    """
    m = Map()
    data = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": None,
                "geometry": {"type": "Point", "coordinates": [0, 0]},
            }
        ],
    }
    geojson = GeoJson(data).add_to(m)
    rendered = m.get_root().render()
    expected = (
        f"{geojson.get_name()}.setStyle(function(feature) "
        "{return (feature.properties || {}).style;});"
    )
    assert expected in rendered


def test_geojson_style_float_feature_ids():
    """Float feature ids are valid GeoJSON and can be used for styling."""
    data = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "id": feature_id,
                "properties": {},
                "geometry": {"type": "Point", "coordinates": [0, 0]},
            }
            for feature_id in (1.5, 2.5, 3.5)
        ],
    }
    m = Map()
    geojson = GeoJson(
        data,
        style_function=lambda f: {"color": "red" if f["id"] == 1.5 else "blue"},
        highlight_function=lambda f: {"weight": 3},
    ).add_to(m)
    assert geojson.feature_identifier == "feature.id"
    rendered = m.get_root().render()
    assert geojson.style_map == {
        '{"color": "red"}': [1.5],
        "default": '{"color": "blue"}',
    }
    assert geojson.highlight_map == {"default": '{"weight": 3}'}
    assert "case 1.5:" in rendered
    # The original ids are kept.
    assert [f["id"] for f in geojson.data["features"]] == [1.5, 2.5, 3.5]


def test_geojson_style_numpy_values():
    """Style values taken from a dataframe or array are often numpy scalars."""
    data = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "id": feature_id,
                "properties": {},
                "geometry": {"type": "Point", "coordinates": [0, 0]},
            }
            for feature_id in ("a", "b", "c")
        ],
    }
    m = Map()
    geojson = GeoJson(
        data,
        style_function=lambda f: {"weight": np.int64(5 if f["id"] == "a" else 2)},
        highlight_function=lambda f: {"fillOpacity": np.float32(0.5)},
    ).add_to(m)
    m.get_root().render()
    assert geojson.style_map == {'{"weight": 5}': ["a"], "default": '{"weight": 2}'}
    assert geojson.highlight_map == {"default": '{"fillOpacity": 0.5}'}


def test_geojson_event_handler():
    """Test that event handlers are properly generated"""
    m = Map()
    data = {"type": "FeatureCollection", "features": []}
    geojson = GeoJson(data, style_function=lambda x: {}).add_to(m)
    fn = JsCode("""
        function f(e) {
            console.log("only for testing")
        }
    """)
    geojson.add_child(EventHandler("mouseover", fn))
    rendered = m.get_root().render()
    assert fn.js_code in rendered


def test_geometry_collection_get_bounds():
    """Assert #1599 is fixed"""
    geojson_data = {
        "geometries": [
            {
                "coordinates": [
                    [
                        [-1, 1],
                        [0, 2],
                        [-3, 4],
                        [2, 0],
                    ]
                ],
                "type": "Polygon",
            },
        ],
        "type": "GeometryCollection",
    }
    assert folium.GeoJson(geojson_data).get_bounds() == [[0, -3], [4, 2]]


@pytest.mark.parametrize("container", ["geometry", "feature", "feature_collection"])
@pytest.mark.parametrize("collection", ["multiple", "nested", "empty"])
def test_geometry_collection_bounds_all_members(container, collection):
    geometries = [
        {"type": "Point", "coordinates": [2, 1]},
        {"type": "LineString", "coordinates": [[-3, 4], [40, 30]]},
    ]
    expected = [[1, -3], [30, 40]]
    if collection == "nested":
        geometries = [
            {"type": "GeometryCollection", "geometries": []},
            {"type": "GeometryCollection", "geometries": geometries},
        ]
    elif collection == "empty":
        geometries = []
        expected = [[None, None], [None, None]]

    data = {"type": "GeometryCollection", "geometries": geometries}
    if container != "geometry":
        data = {"type": "Feature", "properties": {}, "geometry": data}
    if container == "feature_collection":
        data = {
            "type": "FeatureCollection",
            "features": [
                {"type": "Feature", "properties": {}, "geometry": None},
                data,
            ],
        }

    m = folium.Map()
    layer = folium.GeoJson(data).add_to(m)
    assert layer.get_bounds() == expected
    assert m.get_bounds() == expected


@pytest.mark.parametrize(
    "data, use_jenks, expected_color, expected_opacity",
    [
        (None, False, "blue", 0.6),
        ({}, False, "purple", 0.1),
        ({}, True, "purple", 0.1),
        (np.array([[2, 10], [3, 20]]), False, "purple", 0.1),
    ],
)
def test_choropleth_missing_key(data, use_jenks, expected_color, expected_opacity):
    """Omitted data uses the plain fill. Empty data has no values to classify."""
    feature = {
        "type": "Feature",
        "id": 1,
        "properties": {},
        "geometry": {"type": "Point", "coordinates": [1, 2]},
    }
    layer = Choropleth(
        feature,
        data=data,
        key_on="feature.id",
        use_jenks=use_jenks,
        nan_fill_color="purple",
        nan_fill_opacity=0.1,
    )
    style = layer.geojson.style_function(feature)
    assert style["fillColor"] == expected_color
    assert style["fillOpacity"] == expected_opacity
    if data is None or len(data) == 0:
        assert layer.color_scale is None


@pytest.mark.parametrize("use_jenks", [False, True])
def test_choropleth_all_values_missing(use_jenks):
    """A column of missing measurements has no range to show in a legend."""
    feature = {
        "type": "Feature",
        "id": "a",
        "properties": {},
        "geometry": {"type": "Point", "coordinates": [1, 2]},
    }
    layer = Choropleth(
        feature,
        data={"a": pd.NA, "b": None, "c": np.nan},
        key_on="feature.id",
        use_jenks=use_jenks,
        nan_fill_color="purple",
        nan_fill_opacity=0.1,
    )
    style = layer.geojson.style_function(feature)
    assert style["fillColor"] == "purple"
    assert style["fillOpacity"] == 0.1
    assert layer.color_scale is None


@pytest.mark.parametrize("use_jenks", [False, True])
def test_choropleth_decimal_values(use_jenks):
    """Numeric database columns contain decimals. They get the colors of floats."""
    values = {1: 1.5, 2: 2.25, 3: 7.0, 4: 7.5, 5: None}
    decimals = {k: None if v is None else Decimal(str(v)) for k, v in values.items()}
    features = [
        {
            "type": "Feature",
            "id": key,
            "properties": {},
            "geometry": {"type": "Point", "coordinates": [1, 2]},
        }
        for key in values
    ]
    expected, actual = (
        Choropleth(
            {"type": "FeatureCollection", "features": features},
            data=data,
            key_on="feature.id",
            bins=3,
            use_jenks=use_jenks,
        ).geojson.style_function
        for data in (values, decimals)
    )
    assert [actual(f) for f in features] == [expected(f) for f in features]


def test_geojson_decimal_properties():
    class Table:
        __geo_interface__ = {
            "type": "Feature",
            "properties": {"price": Decimal("12.5")},
            "geometry": {"type": "Point", "coordinates": [1, 2]},
        }

    geojson = GeoJson(Table(), tooltip=folium.GeoJsonTooltip(["price"]))
    assert geojson.data["properties"] == {"price": 12.5}


def test_choropleth_get_by_key():
    geojson_data = {
        "id": "0",
        "type": "Feature",
        "properties": {"idx": 0, "value": 78.0},
        "geometry": {
            "type": "Polygon",
            "coordinates": [
                [
                    [1, 2],
                    [3, 4],
                ]
            ],
        },
    }

    # Test with string path in key_on
    assert Choropleth._get_by_key(geojson_data, "properties.idx") == 0
    assert Choropleth._get_by_key(geojson_data, "properties.value") == 78.0

    # Test with combined string path and numerical index in key_on
    assert Choropleth._get_by_key(geojson_data, "geometry.coordinates.0.0") == [1, 2]


@pytest.mark.parametrize("properties", [None, {}, {"codes": []}, {"codes": "a"}])
def test_choropleth_missing_nested_key(properties):
    feature = {
        "type": "Feature",
        "properties": properties,
        "geometry": {"type": "Point", "coordinates": [1, 2]},
    }
    with pytest.raises(ValueError, match=r"properties\.codes\.0.*not found in GeoJSON"):
        Choropleth(feature, data={"a": 1}, key_on="feature.properties.codes.0")


def test_choropleth_key_on_numeric_property_name():
    """Property names such as a year are keys of a dict, not list indices."""
    geojson_data = {
        "type": "Feature",
        "properties": {"2020": "a", "codes": {"0": ["b", "c"]}},
        "geometry": {"type": "Point", "coordinates": [1, 2]},
    }
    assert Choropleth._get_by_key(geojson_data, "properties.2020") == "a"
    assert Choropleth._get_by_key(geojson_data, "properties.codes.0.1") == "c"

    choropleth = Choropleth(
        geojson_data,
        data={"a": 1, "z": 2},
        key_on="feature.properties.2020",
        fill_color="YlGn",
        nan_fill_color="black",
    )
    style = choropleth.geojson.style_function(geojson_data)
    assert style["fillColor"] != "black"


@pytest.mark.parametrize(
    "use_jenks, bins, expected",
    [
        (True, 3, [0, 0, 0, 1, 1, 2, 2]),
        (False, [1, 2, 11, 101], [0, 1, 1, 1, 2, 2, 2]),
    ],
)
def test_choropleth_break_colors(use_jenks, bins, expected):
    """Jenks breaks end a class, while histogram edges start the next one."""
    values = [1, 2, 2, 10, 11, 100, 101]
    features = [
        {
            "type": "Feature",
            "id": str(i),
            "properties": {},
            "geometry": {"type": "Point", "coordinates": [i, 0]},
        }
        for i in range(len(values))
    ]
    layer = Choropleth(
        {"type": "FeatureCollection", "features": features},
        data={str(i): value for i, value in enumerate(values)},
        key_on="feature.id",
        bins=bins,
        use_jenks=use_jenks,
    )
    colors = color_brewer("Blues", n=3)
    for feature, value, group in zip(features, values, expected):
        assert layer.geojson.style_function(feature)["fillColor"] == colors[group]
        if use_jenks:
            assert layer.color_scale.rgb_hex_str(value) == colors[group]


VEGA_SCRIPT_PAYLOAD = "</script><script>alert(1)</script>"


def test_vegalite_escapes_script_tags():
    spec = {
        "$schema": "https://vega.github.io/schema/vega-lite/v5.json",
        "data": {"values": [{"a": VEGA_SCRIPT_PAYLOAD, "b": 1}]},
        "mark": "bar",
        "encoding": {
            "x": {"field": "a", "type": "nominal"},
            "y": {"field": "b", "type": "quantitative"},
        },
    }
    m = Map()
    popup = Popup().add_to(folium.Marker([0, 0]).add_to(m))
    vegalite = folium.VegaLite(spec).add_to(popup)
    out = m._parent.render()

    assert VEGA_SCRIPT_PAYLOAD not in out
    assert json.loads(vegalite.json) == spec


def test_vega_escapes_script_tags():
    spec = {
        "data": [{"name": "table", "values": [{"x": VEGA_SCRIPT_PAYLOAD}]}],
        "marks": [],
    }
    m = Map()
    popup = Popup().add_to(folium.Marker([0, 0]).add_to(m))
    vega = folium.Vega(spec).add_to(popup)
    out = m._parent.render()

    assert VEGA_SCRIPT_PAYLOAD not in out
    assert json.loads(vega.json) == spec


def test_geojson_from_geodataframe_with_dates():
    gpd = pytest.importorskip("geopandas")
    pd = pytest.importorskip("pandas")
    shapely_geometry = pytest.importorskip("shapely.geometry")
    gdf = gpd.GeoDataFrame(
        {
            "when": pd.to_datetime(["2020-01-02 03:04:05", None]),
            "utc": pd.to_datetime(["2020-01-02", "2020-01-03"]).tz_localize("UTC"),
            "day": [datetime.date(2020, 1, 2), datetime.date(2020, 1, 3)],
        },
        geometry=[shapely_geometry.Point(0, 0), shapely_geometry.Point(1, 1)],
        crs=4326,
    )
    geojson = GeoJson(gdf)
    props = [f["properties"] for f in geojson.data["features"]]
    assert props[0] == {
        "when": "2020-01-02T03:04:05",
        "utc": "2020-01-02T00:00:00+00:00",
        "day": "2020-01-02",
    }
    assert props[1]["when"] is None
    m = Map()
    geojson.add_to(m)
    assert "2020-01-02T03:04:05" in m.get_root().render()


def test_vegalite_step_size():
    spec = {
        "$schema": "https://vega.github.io/schema/vega-lite/v5.json",
        "width": {"step": 20},
        "height": {"step": 30, "for": "position"},
        "mark": "bar",
    }
    chart = folium.VegaLite(spec)

    # The same as for a chart without a size.
    assert chart.width == (100.0, "%")
    assert chart.height == (100.0, "%")
    assert chart.data["width"] == {"step": 20}

    assert folium.VegaLite(spec, width=300).width == (300.0, "px")


@pytest.mark.parametrize("dimension", ["width", "height"])
def test_vegalite_container_size(dimension):
    spec = {
        "$schema": "https://vega.github.io/schema/vega-lite/v5.json",
        dimension: "container",
        "mark": "bar",
    }
    chart = folium.VegaLite(spec)

    # The chart fills its div, so the div gets the same size as without one.
    assert getattr(chart, dimension) == (100.0, "%")
    assert chart.data[dimension] == "container"


def _squares(*ids):
    """Return a FeatureCollection with a square for each id."""
    features = []
    for i, feature_id in enumerate(ids):
        ring = [[2 * i, 0], [2 * i + 1, 0], [2 * i + 1, 1], [2 * i, 0]]
        features.append(
            {
                "type": "Feature",
                "id": feature_id,
                "properties": {},
                "geometry": {"type": "Polygon", "coordinates": [ring]},
            }
        )
    return {"type": "FeatureCollection", "features": features}


def test_geojson_keeps_feature_ids_that_are_not_unique():
    ids = ["IT", "IT", "FR"]
    colors = {"IT": "red", "FR": "blue"}
    geojson = GeoJson(
        _squares(*ids), style_function=lambda x: {"color": colors[x["id"]]}
    )
    geojson.add_to(m := Map())
    m.get_root().render()

    assert [x["id"] for x in geojson.data["features"]] == ids
    default = json.loads(geojson.style_map["default"])["color"]
    drawn = {
        feature: json.loads(style)["color"]
        for style, features in geojson.style_map.items()
        if style != "default"
        for feature in features
    }
    result = [drawn.get(x["_folium_id"], default) for x in geojson.data["features"]]
    assert result == [colors[x] for x in ids]


def test_choropleth_with_two_features_with_the_same_id():
    choropleth = Choropleth(
        _squares("IT", "IT", "FR"), data={"IT": 1, "FR": 5}, key_on="feature.id"
    )
    choropleth.add_to(m := Map())
    m.get_root().render()

    first, second, third = (
        choropleth.geojson.style_function(x)["fillColor"]
        for x in choropleth.geojson.data["features"]
    )
    assert first == second != third
    assert "black" not in (first, third)


@pytest.mark.parametrize(
    "bins, expected",
    [
        ([0, 10], ["#31a354", "#31a354"]),
        ([0, 2, 10], ["#f7fcb9", "#31a354"]),
    ],
)
def test_choropleth_fewer_than_three_bins(bins, expected):
    geojson_data = {
        "type": "FeatureCollection",
        "features": [
            {"type": "Feature", "id": key, "properties": {}, "geometry": None}
            for key in ("a", "b")
        ],
    }
    choropleth = Choropleth(
        geojson_data,
        data={"a": 1, "b": 3},
        key_on="feature.id",
        fill_color="YlGn",
        bins=bins,
    )
    colors = [
        choropleth.geojson.style_function(feature)["fillColor"]
        for feature in geojson_data["features"]
    ]
    assert colors == expected


def test_topojson_get_bounds_ignores_points_of_other_objects():
    """Only the object at object_path is drawn."""
    topology = {
        "type": "Topology",
        "objects": {
            "near": {"type": "MultiPoint", "coordinates": [[4, 50], [5, 51]]},
            "far": {"type": "Point", "coordinates": [100, -40]},
        },
        "arcs": [],
    }
    topojson = folium.TopoJson(topology, "objects.near")
    assert topojson.get_bounds() == [[50, 4], [51, 5]]


def test_topojson_get_bounds_ignores_arcs_of_other_objects():
    """Only the selected object's arcs and points contribute to the map bounds."""
    topology = {
        "type": "Topology",
        "objects": {
            "near": {
                "type": "GeometryCollection",
                "geometries": [
                    {"type": "Point", "coordinates": [0, 0]},
                    # -2 refers to arc 1, traversed in reverse.
                    {"type": "MultiPolygon", "arcs": [[[-2]]]},
                ],
            },
            "far": {"type": "LineString", "arcs": [0]},
        },
        "arcs": [
            [[100, 20], [1, 1]],
            [[1, 1], [0, 2], [2, 0], [0, -2], [-2, 0]],
        ],
        "transform": {"scale": [1, 1], "translate": [4, 50]},
    }
    map_ = folium.Map()
    near = folium.TopoJson(topology, "objects.near").add_to(map_)
    far = folium.TopoJson(topology, "objects.far")

    assert near.get_bounds() == [[50, 4], [53, 7]]
    assert map_.get_bounds() == [[50, 4], [53, 7]]
    assert far.get_bounds() == [[70, 104], [71, 105]]


@pytest.mark.parametrize(
    "transform, expected",
    [
        (None, [[-5, -4], [7, 5]]),
        ({"scale": [2, 0.5], "translate": [10, 40]}, [[37.5, 2], [43.5, 26]]),
    ],
)
def test_topojson_bounds_mix_points_and_independent_arcs(transform, expected):
    """Combine point extrema with arcs whose delta origins reset independently."""
    topology = {
        "type": "Topology",
        "objects": {
            "route": {
                "type": "GeometryCollection",
                "geometries": [
                    {"type": "Point", "coordinates": [2, -5]},
                    {"type": "MultiPoint", "coordinates": [[-4, 2, 9], [0, 7, 8]]},
                    {"type": "MultiLineString", "arcs": [[0], [-2], [1]]},
                ],
            }
        },
        "arcs": [[[1, 2], [2, 3]], [[5, 1], [3, -1]]],
    }
    if transform is not None:
        topology["transform"] = transform

    layer = folium.TopoJson(topology, "objects.route")
    assert layer.get_bounds() == expected
