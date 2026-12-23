import pytest
from selenium.webdriver import ActionChains, Keys

import folium
from folium.plugins import TimeSliderChoropleth
from folium.utilities import temp_html_filepath


@pytest.mark.parametrize("feature_id", ["Madrid", "New York", "US.CA"])
def test_time_slider_feature_highlight(driver, feature_id):
    def square(name, x):
        ring = [[x, 0], [x + 1, 0], [x + 1, 1], [x, 1], [x, 0]]
        return {
            "type": "Feature",
            "id": name,
            "properties": {},
            "geometry": {"type": "Polygon", "coordinates": [ring]},
        }

    data = {
        "type": "FeatureCollection",
        "features": [square(feature_id, 0), square("missing", 2)],
    }
    styles = {
        feature_id: {
            "0": {"color": "red", "opacity": 0.5},
            "1": {"color": "blue", "opacity": 0.8},
        }
    }
    m = folium.Map((0.5, 1.5), tiles=None, zoom_start=7)
    plugin = TimeSliderChoropleth(data, styles, highlight=True).add_to(m)

    with temp_html_filepath(m.get_root().render()) as filepath:
        driver.get_file(filepath)
        prefix = plugin.get_name() + "-feature-"
        styled = driver.wait_until(f'path[id="{prefix}{feature_id}"]')
        missing = driver.wait_until(f'path[id="{prefix}missing"]')
        assert styled.get_dom_attribute("fill") == "red"

        ActionChains(driver).move_to_element(styled).perform()
        assert styled.value_of_css_property("fill-opacity") == "1"
        ActionChains(driver).move_to_element(missing).perform()
        assert styled.value_of_css_property("fill-opacity") == "0.5"
        assert missing.value_of_css_property("fill-opacity") == "0"
        ActionChains(driver).move_to_element(styled).perform()
        slider = driver.wait_until(f"#slider_{plugin.get_name()} input")
        slider.send_keys(Keys.ARROW_RIGHT)
        assert styled.get_dom_attribute("fill") == "blue"
        assert styled.value_of_css_property("fill-opacity") == "0.8"
        driver.verify_js_logs()
