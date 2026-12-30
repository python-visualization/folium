import pytest

import folium
from folium.plugins import MarkerCluster, Search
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


def test_search_geojson_single_feature():
    m = folium.Map([0, 0], tiles=None)
    layer = folium.GeoJson(_geojson_point()).add_to(m)
    Search(layer, search_label="name").add_to(m)

    assert f"{layer.get_name()}searchControl" in m.get_root().render()


def test_search_geojson_single_feature_bad_label():
    m = folium.Map([0, 0], tiles=None)
    layer = folium.GeoJson(_geojson_point()).add_to(m)
    Search(layer, search_label="missing").add_to(m)

    with pytest.raises(AssertionError, match="missing"):
        m.get_root().render()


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


def test_search_resets_geojson_style_before_highlight_and_on_collapse():
    m = folium.Map(tiles=None)
    feature = _geojson_point()
    feature["properties"]["style"] = {"color": "green"}
    layer = folium.GeoJson(
        feature,
        marker=folium.CircleMarker(),
        style_function=lambda feature: {"color": "blue"},
    ).add_to(m)
    search = Search(layer, search_label="name", color="red", weight=9).add_to(m)
    rendered = normalize(search._template.module.script(search))

    reset = f"{layer.get_name()}.resetStyle();"
    found, collapsed = rendered.split("search:collapsed")
    assert found.index(reset) < found.index("e.layer.setStyle(")
    assert reset in collapsed
    assert "feature.properties.style" not in rendered


@pytest.mark.parametrize("layer_type", [folium.GeoJson, folium.TopoJson])
def test_search_restores_feature_styles(layer_type):
    m = folium.Map(tiles=None)
    if layer_type is folium.TopoJson:
        layer = folium.TopoJson(
            _non_collection_topology(),
            "objects.shape",
            style_function=lambda f: {"color": "blue"},
        )
    else:
        feature = _geojson_point()
        feature["properties"]["style"] = {"color": "blue"}
        layer = folium.GeoJson(feature, marker=folium.CircleMarker())
    search = Search(layer.add_to(m), color="red", weight=9).add_to(m)
    rendered = normalize(search._template.module.script(search))

    reset = f"{layer.get_name()}.resetStyle();"
    for handler in rendered.split("search:collapsed"):
        assert handler.index(reset) < handler.index("feature.properties.style")


@pytest.mark.parametrize("group", [folium.FeatureGroup, MarkerCluster])
def test_search_does_not_reset_style_on_groups(group):
    m = folium.Map(tiles=None)
    layer = group().add_to(m)
    search = Search(layer).add_to(m)
    rendered = search._template.module.script(search)

    assert ".resetStyle(" not in rendered
    assert f"{layer.get_name()}.setStyle(" not in rendered
    assert "feature.properties.style" not in rendered
    assert "search:collapsed" not in rendered


def test_search_does_not_overwrite_geojson_inside_feature_group():
    m = folium.Map(tiles=None)
    group = folium.FeatureGroup().add_to(m)
    feature = _geojson_point()
    feature["properties"]["style"] = {"color": "green"}
    folium.GeoJson(
        feature,
        marker=folium.CircleMarker(),
        style_function=lambda f: {"color": "blue"},
    ).add_to(group)
    search = Search(group, search_label="name", color="red").add_to(m)
    rendered = search._template.module.script(search)

    # Highlighting the matched layer still works, without calling
    # L.FeatureGroup.setStyle with a GeoJSON style callback that would
    # overwrite the child GeoJson layer's style_function.
    assert "e.layer.setStyle(" in rendered
    assert ".resetStyle(" not in rendered
    assert f"{group.get_name()}.setStyle(" not in rendered
    assert "feature.properties.style" not in rendered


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


def test_search_topojson_label_present_only_on_later_geometry():
    topology = _non_collection_topology()
    labeled_geometry = topology["objects"]["shape"]
    topology["objects"]["shape"] = {
        "type": "GeometryCollection",
        "geometries": [
            {"type": "Polygon", "arcs": [[1]]},
            labeled_geometry,
        ],
    }
    topology["arcs"].append([[2, 0], [1, 0], [0, 1], [-1, -1]])
    m = folium.Map([0, 0], tiles=None)
    layer = folium.TopoJson(topology, "objects.shape").add_to(m)
    Search(layer, search_label="name", geom_type="Polygon").add_to(m)

    rendered = m.get_root().render()

    assert f"{layer.get_name()}searchControl" in rendered
    assert 'propertyName: "name"' in rendered


@pytest.mark.parametrize("properties", [[], [{"id": 1}, {"id": 2, "name": "B"}]])
def test_search_label_geojson_not_in_first_feature(properties):
    """The label can be missing in the first feature, or there are no features."""
    point = {"type": "Point", "coordinates": [0, 0]}
    features = [
        {"type": "Feature", "geometry": point, "properties": p} for p in properties
    ]
    m = folium.Map()
    data = {"type": "FeatureCollection", "features": features}
    layer = folium.GeoJson(data).add_to(m)
    Search(layer, search_label="name").add_to(m)
    assert 'propertyName: "name"' in m.get_root().render()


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
