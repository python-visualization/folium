from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys

import folium
from folium.features import GeoJsonPopup
from folium.plugins import Timeline, TimelineSlider
from folium.utilities import temp_html_filepath


def test_timeline_slider_updates_popup(driver):
    """Moving the slider changes which feature can be clicked at the same location."""
    features = [
        {
            "type": "Feature",
            "properties": {"name": name, "start": start, "end": start + 2},
            "geometry": {"type": "Point", "coordinates": [0, 0]},
        }
        for name, start in [("First", 0), ("Second", 1)]
    ]
    m = folium.Map([0, 0], tiles=None, fade_animation=False)
    timeline = Timeline({"type": "FeatureCollection", "features": features}).add_to(m)
    GeoJsonPopup(fields=["name"], labels=False).add_to(timeline)
    TimelineSlider(auto_play=False).add_timelines(timeline).add_to(m)

    with temp_html_filepath(m.get_root().render()) as filepath:
        driver.get_file(filepath)
        slider = driver.wait_until("input[type=range]")

        driver.wait_until(".leaflet-marker-icon").click()
        assert driver.wait_until(".leaflet-popup-content").text == "First"

        # The second marker appears and disappears while the first stays active.
        slider.send_keys(Keys.ARROW_RIGHT)
        assert len(driver.find_elements(By.CSS_SELECTOR, ".leaflet-marker-icon")) == 2
        slider.send_keys(Keys.HOME)
        assert driver.wait_until(".leaflet-popup-content").text == "First"

        slider.send_keys(Keys.END)
        assert not driver.find_elements(By.CSS_SELECTOR, ".leaflet-popup")
        driver.wait_until(".leaflet-marker-icon").click()
        assert driver.wait_until(".leaflet-popup-content").text == "Second"
        driver.verify_js_logs()
