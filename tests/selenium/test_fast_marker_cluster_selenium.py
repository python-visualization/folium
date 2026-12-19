import pytest
from selenium.webdriver.common.by import By

import folium
from folium.plugins import FastMarkerCluster
from folium.utilities import temp_html_filepath


@pytest.mark.parametrize("show", [False, True])
def test_fast_marker_cluster_show(driver, show):
    m = folium.Map((0, 0), tiles=None, maxZoom=18)
    FastMarkerCluster([[0, 0], [0, 0]], show=show).add_to(m)
    folium.LayerControl(collapsed=False).add_to(m)

    with temp_html_filepath(m.get_root().render()) as filepath:
        driver.get_file(filepath)
        checkbox = driver.wait_until(".leaflet-control-layers-overlays input")
        assert checkbox.is_selected() == show
        assert bool(driver.find_elements(By.CSS_SELECTOR, ".marker-cluster")) == show
        checkbox.click()
        assert bool(driver.find_elements(By.CSS_SELECTOR, ".marker-cluster")) != show
        driver.verify_js_logs()
