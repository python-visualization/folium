import branca.colormap
import pytest
from selenium.webdriver.common.by import By

import folium
import folium.plugins
from folium.utilities import temp_html_filepath


def create_colormap(caption):
    return branca.colormap.LinearColormap(["red", "blue"], caption=caption)


def create_choropleth(name, **kwargs):
    ring = [[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]
    feature = {
        "type": "Feature",
        "id": "a",
        "properties": {},
        "geometry": {"type": "Polygon", "coordinates": [ring]},
    }
    return folium.Choropleth(
        {"type": "FeatureCollection", "features": [feature]},
        data={"a": 1},
        key_on="feature.id",
        name=name,
        legend_name=name,
        **kwargs,
    )


def get_visible_legends(driver):
    return [
        legend.find_element(By.CSS_SELECTOR, ".caption").get_attribute("textContent")
        for legend in driver.find_elements(By.CSS_SELECTOR, ".legend svg")
        if legend.value_of_css_property("display") != "none"
    ]


def click_layer(driver, index):
    selector = ".leaflet-control-layers-selector"
    driver.find_elements(By.CSS_SELECTOR, selector)[index].click()


@pytest.mark.parametrize("layer_type", ["feature_group", "choropleth"])
def test_colormap_follows_layer(driver, layer_type):
    """A legend is only visible when its own layer is."""
    m = folium.Map((0, 0), tiles=None)
    for name, show in (("A", True), ("B", False)):
        if layer_type == "choropleth":
            create_choropleth(name, show=show).add_to(m)
        else:
            group = folium.FeatureGroup(name, show=show).add_to(m)
            create_colormap(name).add_to(group)
    folium.LayerControl(collapsed=False).add_to(m)

    with temp_html_filepath(m.get_root().render()) as filepath:
        driver.get_file(filepath)
        assert driver.wait_until(".leaflet-control-layers")
        assert get_visible_legends(driver) == ["A"]
        click_layer(driver, 0)
        assert get_visible_legends(driver) == []
        click_layer(driver, 1)
        assert get_visible_legends(driver) == ["B"]
        click_layer(driver, 0)
        assert get_visible_legends(driver) == ["A", "B"]
        driver.verify_js_logs()


def test_colormap_shared_by_layers(driver):
    """A shared legend is visible as long as one of its layers is."""
    m = folium.Map((0, 0), tiles=None)
    colormap = create_colormap("shared")
    colormap.add_to(folium.FeatureGroup("A").add_to(m))
    colormap.add_to(folium.FeatureGroup("B").add_to(m))
    folium.LayerControl(collapsed=False).add_to(m)

    with temp_html_filepath(m.get_root().render()) as filepath:
        driver.get_file(filepath)
        assert driver.wait_until(".leaflet-control-layers")
        assert get_visible_legends(driver) == ["shared"]
        click_layer(driver, 0)
        assert get_visible_legends(driver) == ["shared"]
        click_layer(driver, 1)
        assert get_visible_legends(driver) == []
        driver.verify_js_logs()


def test_choropleth_legend_in_dual_map(driver):
    """Each map of a DualMap has a legend that follows the layer on that map."""
    m = folium.plugins.DualMap((0, 0), tiles=None)
    create_choropleth("A").add_to(m)
    folium.LayerControl(collapsed=False).add_to(m)

    with temp_html_filepath(m.get_root().render()) as filepath:
        driver.get_file(filepath)
        assert driver.wait_until(".leaflet-control-layers")
        assert get_visible_legends(driver) == ["A", "A"]
        click_layer(driver, 1)
        assert get_visible_legends(driver) == ["A"]
        driver.verify_js_logs()
