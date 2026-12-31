import pytest

import folium
from folium.plugins import HeatMapWithTime, TimestampedGeoJson
from folium.utilities import temp_html_filepath


@pytest.mark.parametrize("heat_map_first", [True, False])
def test_heat_map_with_time_and_timestamped_geo_json(driver, heat_map_first):
    """Both plugins use Leaflet.TimeDimension, with their own time control."""
    feature = {
        "type": "Feature",
        "geometry": {"type": "Point", "coordinates": [5.0, 48.0]},
        "properties": {"times": ["2026-01-01T12:00:00"]},
    }
    geo_json = TimestampedGeoJson(feature, auto_play=False, date_options="YYYY")
    heat_map = HeatMapWithTime(
        [[[48.0, 5.0]], [[49.0, 6.0]]],
        index=["first", "second"],
        position="topright",
    )
    m = folium.Map([48.0, 5.0], zoom_start=6)
    for layer in (heat_map, geo_json) if heat_map_first else (geo_json, heat_map):
        layer.add_to(m)

    with temp_html_filepath(m.get_root().render()) as filepath:
        driver.get_file(filepath)
        driver.wait_until(".folium-map")
        driver.verify_js_logs()
        driver.wait_until(".leaflet-top .timecontrol-date")

    label = driver.find_element("css selector", ".leaflet-top .timecontrol-date")
    assert label.text == "first"
    label = driver.find_element("css selector", ".leaflet-bottom .timecontrol-date")
    assert label.text == "2026"
