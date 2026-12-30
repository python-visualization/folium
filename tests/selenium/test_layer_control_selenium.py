from selenium.webdriver.common.by import By

import folium
from folium.utilities import temp_html_filepath


def test_layer_control_order_with_numeric_names(driver):
    """Layers with a number as their name keep their place in the control.

    See https://github.com/python-visualization/folium/issues/2021
    """
    m = folium.Map(tiles=None)
    folium.TileLayer("OpenStreetMap", name="Streets").add_to(m)
    folium.TileLayer("CartoDB positron", name="2", show=False).add_to(m)
    for name in ("All years", "2024", "2014"):
        folium.FeatureGroup(name=name).add_to(m)
    folium.LayerControl(collapsed=False).add_to(m)

    with temp_html_filepath(m.get_root().render()) as filepath:
        driver.get_file(filepath)
        driver.wait_until(".leaflet-control-layers-expanded")
        driver.verify_js_logs()

    def names(kind):
        labels = driver.find_elements(
            By.CSS_SELECTOR, f".leaflet-control-layers-{kind} > label"
        )
        return [label.text.strip() for label in labels]

    assert names("base") == ["Streets", "2"]
    assert names("overlays") == ["All years", "2024", "2014"]
