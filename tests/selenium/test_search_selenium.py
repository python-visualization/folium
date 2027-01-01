import pytest
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait

import folium
from folium.plugins import MarkerCluster, Search
from folium.utilities import temp_html_filepath


@pytest.mark.parametrize("search_zoom", [None, 0, 10, 18])
@pytest.mark.parametrize("spacing", [0.002, 0])
def test_search_opens_popup_of_clustered_marker(driver, search_zoom, spacing):
    m = folium.Map([0, 0], zoom_start=3, tiles=None, maxZoom=18)
    cluster = MarkerCluster().add_to(m)
    for i in range(5):
        location = [10 + i * spacing, 10 + i * spacing]
        folium.Marker(location, title=f"m{i}", popup=f"Popup {i}").add_to(cluster)
    Search(cluster, search_label="title", search_zoom=search_zoom).add_to(m)

    with temp_html_filepath(m.get_root().render()) as filepath:
        driver.get_file(filepath)
        search = driver.wait_until(".leaflet-control-search input")
        search.send_keys("m3")
        driver.wait_until(".search-tip")
        search.send_keys(Keys.ENTER)
        popup = driver.wait_until(".leaflet-popup-content")
        assert popup.text == "Popup 3"
        driver.verify_js_logs()


def test_search_marker_of_hidden_cluster(driver):
    m = folium.Map([0, 0], zoom_start=3, tiles=None, maxZoom=18)
    cluster = MarkerCluster(show=False).add_to(m)
    folium.Marker([10, 20], title="m0", popup="Popup").add_to(cluster)
    Search(cluster, search_label="title").add_to(m)

    with temp_html_filepath(m.get_root().render()) as filepath:
        driver.get_file(filepath)
        search = driver.wait_until(".leaflet-control-search input")
        search.send_keys("m0")
        driver.wait_until(".search-tip")
        search.send_keys(Keys.ENTER)
        WebDriverWait(driver, 10).until(
            lambda d: d.execute_script(
                f"return Math.round({m.get_name()}.getCenter().lng);"
            )
            == 20
        )
        driver.verify_js_logs()
