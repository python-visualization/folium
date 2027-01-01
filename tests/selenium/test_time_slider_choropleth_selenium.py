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


def test_slider_colors_features_with_prefer_canvas(driver):
    data = {
        "type": "Feature",
        "id": "a",
        "properties": {},
        "geometry": {
            "type": "Polygon",
            "coordinates": [[[0, 0], [5, 0], [5, 5], [0, 5], [0, 0]]],
        },
    }
    styles = {
        "a": {
            "0": {"color": "red", "opacity": 1},
            "86400": {"color": "blue", "opacity": 1},
        }
    }
    m = folium.Map([2.5, 2.5], zoom_start=5, tiles=None, prefer_canvas=True)
    group = folium.FeatureGroup().add_to(m)
    TimeSliderChoropleth(data, styles).add_to(group)
    folium.CircleMarker([1, 1]).add_to(m)

    with temp_html_filepath(m.get_root().render()) as filepath:
        driver.get_file(filepath)
        slider = driver.wait_until("input[type=range]")
        path = driver.wait_until("path.leaflet-interactive")
        assert path.get_attribute("fill") == "red"
        slider.send_keys(Keys.ARROW_RIGHT)
        assert path.get_attribute("fill") == "blue"
        # Other vector layers still use the canvas.
        assert driver.find_elements(By.CSS_SELECTOR, "canvas.leaflet-zoom-animated")
        driver.verify_js_logs()
