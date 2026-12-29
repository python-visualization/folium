""" "
Test Vector Layers
------------------

"""

import json

import pytest

from folium import FeatureGroup, Map
from folium.template import tojavascript
from folium.utilities import JsCode, get_bounds, normalize
from folium.vector_layers import (
    Circle,
    CircleMarker,
    Polygon,
    PolyLine,
    Rectangle,
    path_options,
)


def test_circle():
    m = Map()
    radius = 10000
    popup = f"I am {radius} meters"
    location = [-27.551667, -48.478889]

    circle = Circle(
        location=location,
        radius=radius,
        color="black",
        weight=2,
        fill_opacity=0.6,
        opacity=1,
        fill=True,
        popup=popup,
    )
    circle.add_to(m)

    expected_options = {
        "bubblingMouseEvents": True,
        "color": "black",
        "dashArray": None,
        "dashOffset": None,
        "fill": True,
        "fillColor": "black",
        "fillOpacity": 0.6,
        "fillRule": "evenodd",
        "lineCap": "round",
        "lineJoin": "round",
        "opacity": 1,
        "radius": radius,
        "stroke": True,
        "weight": 2,
    }

    m._repr_html_()
    expected_rendered = f"""
    var {circle.get_name()} = L.circle(
    {location},
    {tojavascript(circle.options)}
    )
    .addTo({m.get_name()});
    """  # noqa

    rendered = circle._template.module.script(circle)
    assert normalize(rendered) == normalize(expected_rendered)
    # The 10 km radius is part of the bounds.
    (south, west), (north, east) = circle.get_bounds()
    assert south < location[0] < north
    assert west < location[1] < east
    assert json.dumps(circle.to_dict()) == circle.to_json()
    assert circle.location == [-27.551667, -48.478889]
    assert circle.options == expected_options


def test_circle_marker():
    m = Map()
    radius = 50
    popup = f"I am {radius} pixels"
    location = [-27.55, -48.8]

    circle_marker = CircleMarker(
        location=location,
        radius=radius,
        color="black",
        weight=2,
        fill_opacity=0.6,
        opacity=1,
        fill=True,
        popup=popup,
    )
    circle_marker.add_to(m)

    options = {
        "bubblingMouseEvents": True,
        "color": "black",
        "dashArray": None,
        "dashOffset": None,
        "fill": True,
        "fillColor": "black",
        "fillOpacity": 0.6,
        "fillRule": "evenodd",
        "lineCap": "round",
        "lineJoin": "round",
        "opacity": 1,
        "radius": radius,
        "stroke": True,
        "weight": 2,
    }

    m._repr_html_()
    expected_bounds = [location, location]
    expected_rendered = f"""
    var {circle_marker.get_name()} = L.circleMarker(
    {location},
    {tojavascript(circle_marker.options)}
    )
    .addTo({m.get_name()});
    """  # noqa

    rendered = circle_marker._template.module.script(circle_marker)
    assert normalize(rendered) == normalize(expected_rendered)
    assert circle_marker.get_bounds() == expected_bounds
    assert json.dumps(circle_marker.to_dict()) == circle_marker.to_json()
    assert circle_marker.location == location
    assert circle_marker.options == options


def test_rectangle():
    m = Map()

    location = [[45.6, -122.8], [45.61, -122.7]]
    rectangle = Rectangle(
        bounds=location,
        popup="I am a rectangle",
        color="black",
        weight=2,
        fill_opacity=0.6,
        opacity=1,
        fill=True,
    )
    rectangle.add_to(m)

    expected_options = {
        "bubblingMouseEvents": True,
        "color": "black",
        "dashArray": None,
        "dashOffset": None,
        "fill": True,
        "fillColor": "black",
        "fillOpacity": 0.6,
        "fillRule": "evenodd",
        "lineCap": "round",
        "lineJoin": "round",
        "noClip": False,
        "opacity": 1,
        "smoothFactor": 1.0,
        "stroke": True,
        "weight": 2,
    }

    m._repr_html_()
    expected_rendered = f"""
    var {rectangle.get_name()} = L.rectangle(
    {location},
    {tojavascript(rectangle.options)}
    )
    .addTo({m.get_name()});
    """

    rendered = rectangle._template.module.script(rectangle)
    assert normalize(rendered) == normalize(expected_rendered)
    assert rectangle.get_bounds() == location
    assert json.dumps(rectangle.to_dict()) == rectangle.to_json()
    assert rectangle.options == expected_options


def test_polygon_marker():
    m = Map()
    locations = [
        [35.6636, 139.7634],
        [35.6629, 139.7664],
        [35.6663, 139.7706],
        [35.6725, 139.7632],
        [35.6728, 139.7627],
        [35.6720, 139.7606],
        [35.6682, 139.7588],
        [35.6663, 139.7627],
    ]
    polygon = Polygon(locations=locations, popup="I am a polygon")
    polygon.add_to(m)

    expected_options = {
        "bubblingMouseEvents": True,
        "color": "#3388ff",
        "dashArray": None,
        "dashOffset": None,
        "fill": False,
        "fillColor": "#3388ff",
        "fillOpacity": 0.2,
        "fillRule": "evenodd",
        "lineCap": "round",
        "lineJoin": "round",
        "noClip": False,
        "opacity": 1.0,
        "smoothFactor": 1.0,
        "stroke": True,
        "weight": 3,
    }

    m._repr_html_()
    expected_rendered = f"""
    var {polygon.get_name()} = L.polygon(
    {locations},
    {tojavascript(polygon.options)}
    )
    .addTo({m.get_name()});
    """

    rendered = polygon._template.module.script(polygon)
    assert normalize(rendered) == normalize(expected_rendered)
    assert polygon.get_bounds() == get_bounds(locations)
    assert json.dumps(polygon.to_dict()) == polygon.to_json()
    assert polygon.options == expected_options


def test_polyline():
    m = Map()
    locations = [[40.0, -80.0], [45.0, -80.0]]
    polyline = PolyLine(locations=locations, popup="I am PolyLine")
    polyline.add_to(m)

    expected_options = {
        "smoothFactor": 1.0,
        "noClip": False,
        "bubblingMouseEvents": True,
        "color": "#3388ff",
        "dashArray": None,
        "dashOffset": None,
        "fill": False,
        "fillColor": "#3388ff",
        "fillOpacity": 0.2,
        "fillRule": "evenodd",
        "lineCap": "round",
        "lineJoin": "round",
        "opacity": 1.0,
        "stroke": True,
        "weight": 3,
    }

    m._repr_html_()
    expected_rendered = f"""
    var {polyline.get_name()} = L.polyline(
    {locations},
    {tojavascript(polyline.options)}
    )
    .addTo({m.get_name()});
    """

    rendered = polyline._template.module.script(polyline)
    assert normalize(rendered) == normalize(expected_rendered)
    assert polyline.get_bounds() == get_bounds(locations)
    assert json.dumps(polyline.to_dict()) == polyline.to_json()
    assert polyline.options == expected_options


def test_mulyipolyline():
    m = Map()

    locations = [
        [[45.51, -122.68], [37.77, -122.43], [34.04, -118.2]],
        [[40.78, -73.91], [41.83, -87.62], [32.76, -96.72]],
    ]

    multipolyline = PolyLine(locations=locations, popup="MultiPolyLine")
    multipolyline.add_to(m)

    expected_options = {
        "smoothFactor": 1.0,
        "noClip": False,
        "bubblingMouseEvents": True,
        "color": "#3388ff",
        "dashArray": None,
        "dashOffset": None,
        "fill": False,
        "fillColor": "#3388ff",
        "fillOpacity": 0.2,
        "fillRule": "evenodd",
        "lineCap": "round",
        "lineJoin": "round",
        "opacity": 1.0,
        "stroke": True,
        "weight": 3,
    }

    m._repr_html_()
    expected_rendered = f"""
    var {multipolyline.get_name()} = L.polyline(
    {locations},
    {tojavascript(multipolyline.options)}
    )
    .addTo({m.get_name()});
    """

    rendered = multipolyline._template.module.script(multipolyline)
    assert normalize(rendered) == normalize(expected_rendered)
    assert multipolyline.get_bounds() == get_bounds(locations)
    assert json.dumps(multipolyline.to_dict()) == multipolyline.to_json()
    assert multipolyline.options == expected_options


def test_path_options_lower_camel_case():
    options = path_options(fill_color="red", fillOpacity=0.3)
    assert options["fillColor"] == "red"
    assert options["fillOpacity"] == 0.3


def test_path_options_passes_through_extra_leaflet_options():
    """Leaflet Path options not named explicitly should not be dropped.

    ``interactive``, ``pane``, ``renderer`` and friends used to vanish from
    vector overlays even though the other folium option builders forward
    arbitrary **kwargs to Leaflet.
    """
    options = path_options(
        line=False,
        radius=10,
        interactive=False,
        pane="overlayPane",
        custom_option="x",
    )
    assert options["interactive"] is False
    assert options["pane"] == "overlayPane"
    # snake_case is camelised like the named options
    assert options["customOption"] == "x"


def test_path_options_fill_color_overrides_fill():
    options = path_options(fill_color="red", fill=False)
    assert options["fill"] is True
    assert options["fillColor"] == "red"


def test_circle_marker_forwards_interactive():
    m = Map()
    marker = CircleMarker(location=[0, 0], radius=5, interactive=False)
    marker.add_to(m)
    rendered = normalize(m._parent.render())
    assert '"interactive": false' in rendered


@pytest.mark.parametrize(
    "layer_class, location",
    [
        (PolyLine, [[0, 0], [1, 1]]),
        (Polygon, [[0, 0], [1, 1], [0, 1]]),
        (Rectangle, [[0, 0], [1, 1]]),
        (Circle, [0, 0]),
        (CircleMarker, [0, 0]),
    ],
)
def test_jscode_options(layer_class, location):
    m = Map()
    renderer = JsCode("L.canvas({padding: 1})")
    layer_class(location, renderer=renderer).add_to(m)
    rendered = normalize(m.get_root().render())
    assert '"renderer": L.canvas({padding: 1}),' in rendered


def test_zero_radius_is_kept():
    """A radius of 0 must reach Leaflet instead of falling back to its default.

    Leaflet's default radius is 10 (pixels for CircleMarker, meters for
    Circle), so dropping a 0 drew zero-valued points as visible circles.
    """
    assert path_options(radius=0)["radius"] == 0
    assert Circle(location=[0, 0], radius=0).options["radius"] == 0
    assert CircleMarker(location=[0, 0], radius=0).options["radius"] == 0
    # radius=None still means "don't set it", as for polygons and lines.
    assert "radius" not in path_options(line=True, radius=None)


@pytest.mark.parametrize("coordinate_type", [float, str])
@pytest.mark.parametrize("as_iterator", [False, True])
def test_polygon_with_multiple_polygons_and_holes(coordinate_type, as_iterator):
    locations = [
        [
            [[0, 0], [0, 4], [4, 4], [4, 0]],
            [[1, 1], [1, 2], [2, 2], [2, 1]],
        ],
        [[[10, 10], [10, 12], [12, 12], [12, 10]]],
    ]
    converted = [
        [
            [[coordinate_type(value) for value in point] for point in ring]
            for ring in polygon
        ]
        for polygon in locations
    ]
    if as_iterator:
        converted = (iter(polygon) for polygon in converted)
    polygon = Polygon(converted).add_to(Map(tiles=None))

    assert polygon.locations == locations
    assert polygon.get_bounds() == [[0, 0], [12, 12]]
    assert json.dumps(polygon.locations) in polygon.get_root().render()


def test_circle_bounds_include_the_radius():
    """The radius is in meters, so fit_bounds must show the whole circle."""
    (south, west), (north, east) = Circle(location=[0, 10], radius=111195).get_bounds()
    assert [south, west, north, east] == pytest.approx([-1, 9, 1, 11], abs=1e-3)
    # A degree of longitude is shorter away from the equator.
    assert Circle(location=[60, 0], radius=111195).get_bounds()[0][1] < -1.9
    # A circle around a pole spans all longitudes.
    (south, west), (north, east) = Circle(
        location=[89.5, 0], radius=100000
    ).get_bounds()
    assert (west, north, east) == (-180, 90, 180)
    # A radius only known in the browser is left out.
    circle = Circle(location=[1, 2], radius=JsCode("5"))
    assert circle.get_bounds() == [[1, 2], [1, 2]]


def test_circle_bounds_with_simple_crs():
    """The radius is in map units on a map that is not of the Earth."""
    m = Map([500, 500], crs="Simple", tiles=None)
    group = FeatureGroup().add_to(m)
    Circle([500, 500], radius=100).add_to(group)
    assert m.get_bounds() == [[400, 400], [600, 600]]
