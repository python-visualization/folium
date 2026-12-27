from selenium.webdriver.common.by import By

import folium
from folium.plugins import FloatHtml
from folium.utilities import temp_html_filepath


def test_float_html_is_inside_its_map(driver):
    m = folium.Map((0, 0), tiles=None, width=400, height=300)
    panel = FloatHtml("<b>Map notes</b>", bottom=5, left=10).add_to(m)

    with temp_html_filepath(m.get_root().render()) as filepath:
        driver.get_file(filepath)
        map_element = driver.wait_until(f"#{m.get_name()}")
        panel_element = map_element.find_element(By.ID, panel.get_name())
        assert panel_element.text == "Map notes"
        assert panel_element.value_of_css_property("position") == "absolute"
        driver.verify_js_logs()
