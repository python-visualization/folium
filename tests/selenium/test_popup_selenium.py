import folium
from folium.utilities import temp_html_filepath


def test_popup_show_in_feature_group(driver):
    """A popup with show=True is open on page load, also if it is in a group."""
    m = folium.Map((0, 0), zoom_start=4, tiles=None)
    group = folium.FeatureGroup().add_to(m)
    folium.Marker((0, 0), popup=folium.Popup("Hello", show=True)).add_to(group)
    with temp_html_filepath(m.get_root().render()) as filepath:
        driver.get_file(filepath)
        popup = driver.wait_until(".leaflet-popup-content")
        driver.verify_js_logs()
    assert popup.text == "Hello"
