import pytest

import folium
from folium.plugins import Search
from folium.utilities import normalize


def test_search_opens_popup_bound_to_geojson_group():
    m = folium.Map([0, 0], tiles=None)
    layer = folium.GeoJson(
        {
            "type": "Feature",
            "properties": {"name": "Example"},
            "geometry": {"type": "Point", "coordinates": [0, 0]},
        },
        popup=folium.GeoJsonPopup(fields=["name"]),
    ).add_to(m)
    search = Search(layer, search_label="name").add_to(m)
    rendered = normalize(search._template.module.script(search))

    # GeoJsonPopup is bound to the group, not to each indexed feature.
    assert normalize(f"else if ({layer.get_name()}.getPopup())") in rendered
    assert (
        normalize(
            f"e.layer.bindPopup({layer.get_name()}.getPopup()).openPopup().unbindPopup();"
        )
        in rendered
    )


def test_search_quotes_strings():
    m = folium.Map([0, 0], tiles=None)
    layer = folium.GeoJson(
        {
            "type": "Feature",
            "properties": {"state's name": "Example"},
            "geometry": {"type": "Point", "coordinates": [0, 0]},
        },
    ).add_to(m)
    search = Search(
        layer,
        search_label="state's name",
        placeholder="Search for a state's name",
    ).add_to(m)
    rendered = normalize(search._template.module.script(search))

    # tojson writes the apostrophe as \u0027, a valid JS string escape.
    assert r'propertyName: "state\u0027s name",' in rendered
    assert r'textPlaceholder: "Search for a state\u0027s name",' in rendered
    assert 'position: "topleft",' in rendered


def _non_collection_topology():
    return {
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


def test_search_topojson_non_collection_geometry():
    m = folium.Map()
    layer = folium.TopoJson(_non_collection_topology(), "objects.shape").add_to(m)
    Search(layer, search_label="name").add_to(m)

    assert f"{layer.get_name()}searchControl" in m.get_root().render()


def test_search_topojson_non_collection_geometry_bad_label():
    m = folium.Map()
    layer = folium.TopoJson(_non_collection_topology(), "objects.shape").add_to(m)
    Search(layer, search_label="missing").add_to(m)

    with pytest.raises(AssertionError, match="missing"):
        m.get_root().render()
