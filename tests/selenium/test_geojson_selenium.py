import pytest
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
