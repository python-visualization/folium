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
