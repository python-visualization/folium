from selenium.webdriver.common.by import By

import folium
from folium.plugins import Legend
from folium.utilities import temp_html_filepath


def test_legend_follows_layer_visibility(driver):
    m = folium.Map([0, 0], tiles=None)
    stop = folium.CircleMarker([0, 0], color="blue").add_to(m)
    Legend({"Stop": "blue"}, shape="circle").add_to(stop)
    routes = folium.FeatureGroup("Routes", show=False).add_to(m)
    route = folium.PolyLine([[0, 0], [0, 1]], color="red").add_to(routes)
    Legend({"Bus": "red"}, shape="line").add_to(route)
    folium.LayerControl(collapsed=False).add_to(m)

    def labels():
        items = driver.find_elements(By.CSS_SELECTOR, ".folium-legend-item")
        return sorted(item.text for item in items)

    with temp_html_filepath(m.get_root().render()) as filepath:
        driver.get_file(filepath)
        driver.verify_js_logs()
        toggle = driver.wait_until(".leaflet-control-layers-overlays input")
        assert labels() == ["Stop"]
        toggle.click()
        assert labels() == ["Bus", "Stop"]
        toggle.click()
        assert labels() == ["Stop"]
        driver.verify_js_logs()
