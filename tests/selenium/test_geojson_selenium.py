import pytest
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.by import By

import folium
import folium.plugins
from folium.utilities import temp_html_filepath


def test_geojson(driver):
    """Verify that loading data in GeoJson works well for different use cases.

    Prevent two regressions:
    - https://github.com/python-visualization/folium/pull/1190
    - https://github.com/python-visualization/folium/pull/1289

    """
    data_url = "https://cdn.jsdelivr.net/gh/python-visualization/folium@main/examples/data/search_bars_rome.json"

    m = folium.Map((41.9, 12.5), zoom_start=10, tiles="cartodbpositron")
    marker_cluster = folium.plugins.MarkerCluster(name="cluster").add_to(m)
    folium.GeoJson(data_url, embed=False).add_to(marker_cluster)
    folium.GeoJson(data_url, embed=False, show=False, name="geojson").add_to(m)
    folium.LayerControl(collapsed=False).add_to(m)

    html = m.get_root().render()
    with temp_html_filepath(html) as filepath:
        driver.get_file(filepath)
        assert driver.wait_until(".folium-map")
        driver.verify_js_logs()
    # Verify the marker cluster is shown, it's a yellow icon with '18' in it.
    icon = driver.wait_until(".leaflet-marker-icon.marker-cluster > div > span")
    assert icon.text == "18"
    # Verify the second GeoJson layer is not shown, because we used show=False.
    control_label = driver.wait_until(
        ".leaflet-control-layers-overlays > label:nth-of-type(2)"
    )
    assert control_label.text == "geojson"
    control_input = control_label.find_element(By.CSS_SELECTOR, value="input")
    assert control_input.get_attribute("checked") is None


@pytest.mark.parametrize("show", [True, False])
def test_topojson_show(driver, show):
    """LayerControl can toggle a TopoJson layer from either initial state."""
    topology = {
        "type": "Topology",
        "objects": {"point": {"type": "Point", "coordinates": [0, 0]}},
        "arcs": [],
    }
    m = folium.Map((0, 0), tiles=None)
    folium.TopoJson(topology, "objects.point", show=show).add_to(m)
    folium.LayerControl(collapsed=False).add_to(m)

    with temp_html_filepath(m.get_root().render()) as filepath:
        driver.get_file(filepath)
        checkbox = driver.wait_until(".leaflet-control-layers-overlays input")
        marker = ".leaflet-marker-icon"
        assert checkbox.is_selected() == show
        assert bool(driver.find_elements(By.CSS_SELECTOR, marker)) == show
        checkbox.click()
        assert bool(driver.find_elements(By.CSS_SELECTOR, marker)) != show
        driver.verify_js_logs()


def test_choropleth_topojson_highlight(driver):
    """Hovering an area of a TopoJson choropleth highlights only that area."""

    def square(x):
        return [[x, -10], [x + 20, -10], [x + 20, 10], [x, 10], [x, -10]]

    topology = {
        "type": "Topology",
        "objects": {
            "areas": {
                "type": "GeometryCollection",
                "geometries": [
                    {"type": "Polygon", "id": "a", "arcs": [[0]]},
                    {"type": "Polygon", "id": "b", "arcs": [[1]]},
                ],
            }
        },
        "arcs": [square(-30), square(10)],
    }
    m = folium.Map((0, 0), zoom_start=2, tiles=None)
    folium.Choropleth(
        topology,
        topojson="objects.areas",
        data={"a": 1, "b": 2},
        key_on="feature.id",
        fill_opacity=0.5,
        line_weight=1,
        highlight=True,
    ).add_to(m)

    with temp_html_filepath(m.get_root().render()) as filepath:
        driver.get_file(filepath)
        assert driver.wait_until("path.leaflet-interactive")
        area_a, area_b = driver.find_elements(
            By.CSS_SELECTOR, "path.leaflet-interactive"
        )

        def get_style(path):
            attributes = ("fill", "fill-opacity", "stroke", "stroke-width")
            return [path.get_attribute(name) for name in attributes]

        initial_a, initial_b = get_style(area_a), get_style(area_b)
        assert initial_a[1:] == ["0.5", "black", "1"]

        ActionChains(driver).move_to_element(area_a).perform()
        assert get_style(area_a) == [initial_a[0], "0.7", "black", "3"]
        assert get_style(area_b) == initial_b

        ActionChains(driver).move_to_element(area_b).perform()
        assert get_style(area_a) == initial_a
        assert get_style(area_b) == [initial_b[0], "0.7", "black", "3"]
        driver.verify_js_logs()


def test_geojson_null_properties(driver):
    """A feature with "properties": null must not break the map.

    RFC 7946 allows null properties. The default style callback read
    feature.properties.style, which threw a TypeError and stopped the rest
    of the map script, so nothing after it was drawn.
    """
    square = [[[0, 0], [10, 0], [10, 10], [0, 10], [0, 0]]]
    data = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": None,
                "geometry": {"type": "Polygon", "coordinates": square},
            },
            {
                "type": "Feature",
                "properties": {"style": {"color": "red"}},
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [[[x + 20, y] for x, y in square[0]]],
                },
            },
        ],
    }
    m = folium.Map((5, 15), zoom_start=4)
    folium.GeoJson(data).add_to(m)
    folium.Marker((5, 15)).add_to(m)

    html = m.get_root().render()
    with temp_html_filepath(html) as filepath:
        driver.get_file(filepath)
        assert driver.wait_until(".folium-map")
        driver.verify_js_logs()
    paths = driver.find_elements(By.CSS_SELECTOR, "path.leaflet-interactive")
    assert len(paths) == 2
    assert paths[1].get_attribute("stroke") == "red"
    assert driver.find_elements(By.CSS_SELECTOR, ".leaflet-marker-icon")


def test_geojson_highlight_restores_feature_style(driver):
    """A style in the feature properties comes back after hovering."""
    data = {
        "type": "Feature",
        "properties": {"style": {"color": "red", "weight": 2}},
        "geometry": {
            "type": "Polygon",
            "coordinates": [[[0, 0], [10, 0], [10, 10], [0, 10], [0, 0]]],
        },
    }
    m = folium.Map((5, 5), zoom_start=4, tiles=None)
    folium.GeoJson(
        data, highlight_function=lambda f: {"color": "yellow", "weight": 6}
    ).add_to(m)

    with temp_html_filepath(m.get_root().render()) as filepath:
        driver.get_file(filepath)
        path = driver.wait_until("path.leaflet-interactive")
        styles = [(path.get_attribute("stroke"), path.get_attribute("stroke-width"))]
        for event in ["mouseover", "mouseout"]:
            driver.execute_script(
                "arguments[0].dispatchEvent(new MouseEvent(arguments[1], {bubbles: true}))",
                path,
                event,
            )
            styles.append(
                (path.get_attribute("stroke"), path.get_attribute("stroke-width"))
            )
        driver.verify_js_logs()
    assert styles == [("red", "2"), ("yellow", "6"), ("red", "2")]


def test_geojson_on_each_feature(driver):
    """The on_each_feature callback must run without Javascript errors.

    Regression test: a missing semicolon in the GeoJson template made the
    browser call the result of the feature-propagation IIFE with the
    callback as argument, so every map using on_each_feature failed.
    """
    data = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {"name": "point"},
                "geometry": {"type": "Point", "coordinates": [0.0, 0.0]},
            }
        ],
    }
    m = folium.Map((0, 0), zoom_start=5)
    folium.GeoJson(
        data,
        on_each_feature=folium.JsCode("""
            function (feature, layer) {
                layer.bindTooltip(feature.properties.name, {permanent: true});
            }
            """),
    ).add_to(m)

    html = m.get_root().render()
    with temp_html_filepath(html) as filepath:
        driver.get_file(filepath)
        assert driver.wait_until(".folium-map")
        driver.verify_js_logs()
    tooltip = driver.wait_until(".leaflet-tooltip")
    assert tooltip.text == "point"


@pytest.mark.parametrize(
    "detail_type, name",
    [(folium.GeoJsonPopup, "Popup"), (folium.GeoJsonTooltip, "Tooltip")],
)
def test_geojson_detail_style_per_layer(driver, detail_type, name):
    """The style of a popup or tooltip does not change those of other layers."""
    point = {
        "type": "Feature",
        "properties": {"name": "point"},
        "geometry": {"type": "Point", "coordinates": [0.0, 0.0]},
    }
    colors = ["rgb(255, 255, 0)", "rgb(255, 0, 0)"]
    m = folium.Map((0, 0), zoom_start=5)
    layers = [folium.GeoJson(point).add_to(m) for _ in colors]
    for layer, color in zip(layers, colors):
        detail_type(["name"], style=f"background-color: {color};").add_to(layer)

    with temp_html_filepath(m.get_root().render()) as filepath:
        driver.get_file(filepath)
        assert driver.wait_until(".folium-map")
        for layer, color in zip(layers, colors):
            shown = driver.execute_script(f"""
                {layer.get_name()}.open{name}();
                const element = {layer.get_name()}.get{name}().getElement();
                return getComputedStyle(element).backgroundColor;
                """)
            assert shown == color
        driver.verify_js_logs()


@pytest.mark.parametrize("localize", [True, False])
@pytest.mark.parametrize(
    "detail_type, event",
    [(folium.GeoJsonPopup, "click"), (folium.GeoJsonTooltip, "mouseover")],
)
def test_geojson_detail_missing_property(driver, detail_type, event, localize):
    """A feature that lacks one of the fields shows an empty cell for it."""
    data = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {"name": "first", "population": 1000},
                "geometry": {"type": "Point", "coordinates": [0.0, 0.0]},
            },
            {
                "type": "Feature",
                "properties": {"name": "second"},
                "geometry": {"type": "Point", "coordinates": [1.0, 0.0]},
            },
        ],
    }
    m = folium.Map((0, 0), zoom_start=5)
    geojson = folium.GeoJson(data).add_to(m)
    detail = detail_type(fields=["name", "population"], localize=localize)
    detail.add_to(geojson)

    with temp_html_filepath(m.get_root().render()) as filepath:
        driver.get_file(filepath)
        assert driver.wait_until(".folium-map")
        marker = driver.find_elements(By.CSS_SELECTOR, ".leaflet-marker-icon")[1]
        driver.execute_script(
            "arguments[0].dispatchEvent(new MouseEvent(arguments[1], {bubbles: true}))",
            marker,
            event,
        )
        table = driver.wait_until(f".{detail.class_name} table")
        cells = table.find_elements(By.CSS_SELECTOR, "td")
        assert [cell.text for cell in cells] == ["second", ""]
        driver.verify_js_logs()


@pytest.mark.parametrize("detail", ["tooltip", "popup"])
def test_geojson_detail_null_properties(driver, detail):
    """Tooltips and popups show empty values for a feature without properties."""
    data = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": properties,
                "geometry": {"type": "Point", "coordinates": [lon, 0]},
            }
            for lon, properties in ((0, None), (20, {"name": "a"}))
        ],
    }
    m = folium.Map((0, 0), zoom_start=3, tiles=None)
    if detail == "tooltip":
        event = "mouseover"
        kwargs = {"tooltip": folium.GeoJsonTooltip(["name"])}
    else:
        event = "click"
        kwargs = {"popup": folium.GeoJsonPopup(["name"])}
    geojson = folium.GeoJson(data, **kwargs).add_to(m)

    with temp_html_filepath(m.get_root().render()) as filepath:
        driver.get_file(filepath)
        assert driver.wait_until(".leaflet-marker-icon")
        driver.execute_script(f"""
            {geojson.get_name()}.eachLayer(layer => {{
                if (layer.feature.properties === null) {{
                    layer.fire("{event}", {{latlng: layer.getLatLng()}}, true);
                }}
            }});
        """)
        row = driver.wait_until(f".folium{detail} tr")
        assert row.text.strip() == "name"
        driver.verify_js_logs()


def test_search_with_highlight_opens_marker_popup(driver):
    """Ordinary markers have no setStyle method."""
    m = folium.Map([0, 0], tiles=None)
    layer = folium.GeoJson(
        {
            "type": "Feature",
            "properties": {"name": "Manila"},
            "geometry": {"type": "Point", "coordinates": [121, 14.6]},
        },
        popup=folium.GeoJsonPopup(fields=["name"]),
    ).add_to(m)
    folium.plugins.Search(layer, search_label="name", color="red").add_to(m)

    with temp_html_filepath(m.get_root().render()) as filepath:
        driver.get_file(filepath)
        driver.execute_script(f"""
            {layer.get_name()}searchControl.fire('search:locationfound', {{
                layer: {layer.get_name()}.getLayers()[0]
            }});
        """)
        assert "Manila" in driver.wait_until(".leaflet-popup-content").text
