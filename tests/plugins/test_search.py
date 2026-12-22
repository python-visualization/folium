import pytest

import folium
from folium.plugins import Search
from folium.utilities import normalize


@pytest.mark.parametrize("geom_type", ["Point", "Line", "Polygon"])
@pytest.mark.parametrize("zoom", [None, 0, 7])
def test_search_zoom(geom_type, zoom):
    m = folium.Map([0, 0], tiles=None)
    layer = folium.FeatureGroup().add_to(m)
    search = Search(layer, geom_type=geom_type, search_zoom=zoom).add_to(m)
    script = search._template.module.script(search)

    if geom_type == "Point":
        if zoom is None:
            assert "zoom:" not in script
            assert "moveToLocation:" not in script
        elif zoom == 0:
            assert "map.setView(latlng, 0);" in script
        else:
            assert f"zoom: {zoom}," in script
    elif zoom is None:
        assert "var zoom = map.getBoundsZoom(latlng.layer.getBounds());" in script
    else:
        assert f"var zoom = {zoom};" in script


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


def _geojson_point():
    return {
        "type": "Feature",
        "properties": {"name": "Example"},
        "geometry": {"type": "Point", "coordinates": [0, 0]},
    }


def test_search_restores_layer_map_membership():
    m = folium.Map([0, 0], tiles=None)
    layer = folium.GeoJson(_geojson_point(), show=False).add_to(m)
    search = Search(layer, search_label="name").add_to(m)
    rendered = normalize(search._template.module.script(search))

    # L.Control.Search adds its layer to the map, so a layer that was not on
    # the map before must be removed again right after the control is added.
    name = layer.get_name()
    was_on_map = normalize(f"var {name}WasOnMap = {m.get_name()}.hasLayer( {name} );")
    add_control = normalize(f"{m.get_name()}.addControl( {name}searchControl );")
    remove_layer = f"if (!{name}WasOnMap) {{{name}.remove();}}"
    assert was_on_map in rendered
    assert add_control in rendered
    assert remove_layer in rendered
    assert (
        rendered.index(was_on_map)
        < rendered.index(add_control)
        < rendered.index(remove_layer)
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


def test_search_geojson_first_feature_null_properties():
    m = folium.Map([0, 0], tiles=None)
    layer = folium.GeoJson(
        {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "properties": None,
                    "geometry": {"type": "Point", "coordinates": [0, 0]},
                }
            ],
        }
    ).add_to(m)
    Search(layer).add_to(m)
    rendered = m.get_root().render()

    assert f"{layer.get_name()}searchControl" in rendered


def test_search_label_geojson_first_feature_null_properties():
    m = folium.Map([0, 0], tiles=None)
    layer = folium.GeoJson(
        {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "properties": None,
                    "geometry": {"type": "Point", "coordinates": [0, 0]},
                },
                {
                    "type": "Feature",
                    "properties": {"name": "Example"},
                    "geometry": {"type": "Point", "coordinates": [1, 1]},
                },
            ],
        },
    ).add_to(m)
    Search(layer, search_label="name").add_to(m)
    rendered = m.get_root().render()

    assert f"{layer.get_name()}searchControl" in rendered
