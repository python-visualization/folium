from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys

import folium
from folium.plugins import TimeSliderChoropleth
from folium.utilities import temp_html_filepath


def test_sparse_timestamp_borders(driver):
    """Only hide the border when a time-varying feature has no current style."""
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
        for size, key in enumerate(["first", "second", "static"], start=1)
    ]
    styles = {
        "first": {"100": {"color": "red", "opacity": 0}},
        "second": {"200": {"color": "blue", "opacity": 1}},
    }
    m = folium.Map(tiles=None)
    TimeSliderChoropleth(
        {"type": "FeatureCollection", "features": features}, styles, stroke_opacity=0.6
    ).add_to(m)

    with temp_html_filepath(m.get_root().render()) as filepath:
        driver.get_file(filepath)
        slider = driver.wait_until("input[type=range]")
        paths = driver.find_elements(By.CSS_SELECTOR, "path.leaflet-interactive")

        def borders():
            return [path.get_attribute("stroke-opacity") for path in paths]

        assert borders() == ["0.6", "0", "0.6"]
        slider.send_keys(Keys.ARROW_RIGHT)
        assert borders() == ["0", "0.6", "0.6"]
        slider.send_keys(Keys.ARROW_LEFT)
        assert borders() == ["0.6", "0", "0.6"]
        driver.verify_js_logs()
