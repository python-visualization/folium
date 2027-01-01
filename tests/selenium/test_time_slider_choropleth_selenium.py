from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys

import folium
from folium.plugins import TimeSliderChoropleth
from folium.utilities import temp_html_filepath


def test_sparse_timestamp_borders_and_clicks(driver):
    """Inactive features must not draw borders or intercept clicks."""
    features = [
        {
            "type": "Feature",
            "id": key,
            "properties": {},
            "geometry": {
                "type": "MultiPolygon",
                "coordinates": [[[[0, 0], [0, size], [size, 0], [0, 0]]]],
            },
        }
        for size, key in enumerate(["static", "first", "second"], start=1)
    ]
    styles = {
        "first": {"100": {"color": "red", "opacity": 0}},
        "second": {"200": {"color": "blue", "opacity": 1}},
    }
    # All three features overlap at the center, with the static feature underneath.
    m = folium.Map([0.2, 0.2], zoom_start=6, tiles=None)
    TimeSliderChoropleth(
        {"type": "FeatureCollection", "features": features},
        styles,
        stroke_opacity=0.6,
        highlight=True,
    ).add_to(m)

    with temp_html_filepath(m.get_root().render()) as filepath:
        driver.get_file(filepath)
        slider = driver.wait_until("input[type=range]")
        paths = driver.find_elements(By.CSS_SELECTOR, "path.leaflet-interactive")

        def borders():
            return [path.get_attribute("stroke-opacity") for path in paths]

        def click_target():
            return driver.execute_script(
                "return document.elementFromPoint(innerWidth / 2, innerHeight / 2);"
            )

        assert borders() == ["0.6", "0.6", "0"]
        assert click_target() == paths[1]
        slider.send_keys(Keys.ARROW_RIGHT)
        assert borders() == ["0.6", "0", "0.6"]
        assert click_target() == paths[2]
        slider.send_keys(Keys.ARROW_LEFT)
        assert borders() == ["0.6", "0.6", "0"]
        assert click_target() == paths[1]
        driver.verify_js_logs()


def test_slider_in_hidden_feature_group(driver):
    m = folium.Map(tiles=None)
    group = folium.FeatureGroup(show=False).add_to(m)
    data = {"type": "FeatureCollection", "features": []}
    TimeSliderChoropleth(data, {"a": {1: {}, 2: {}}}).add_to(group)
    folium.LayerControl(collapsed=False).add_to(m)

    with temp_html_filepath(m.get_root().render()) as filepath:
        driver.get_file(filepath)
        checkbox = driver.wait_until(".leaflet-control-layers-overlays input")
        slider = driver.find_element(By.CSS_SELECTOR, "input[type=range]")
        assert not slider.is_displayed()
        checkbox.click()
        assert slider.is_displayed()
        checkbox.click()
        assert not slider.is_displayed()
        driver.verify_js_logs()


def test_slider_displays_fractional_seconds(driver):
    data = {"type": "FeatureCollection", "features": []}
    styles = {"a": {1.25: {}, 1.75: {}}}
    m = folium.Map(tiles=None)
    TimeSliderChoropleth(data, styles, date_options="ss.SSS").add_to(m)

    with temp_html_filepath(m.get_root().render()) as filepath:
        driver.get_file(filepath)
        label = driver.wait_until("output")
        assert label.text == "01.250"
        driver.wait_until("input[type=range]").send_keys(Keys.ARROW_RIGHT)
        assert label.text == "01.750"
