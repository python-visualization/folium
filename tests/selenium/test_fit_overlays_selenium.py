import pytest

import folium
from folium.plugins import HeatMap, MarkerCluster
from folium.utilities import temp_html_filepath

POINTS = [(40, -75), (41, -73)]


def add_markers(group):
    for point in POINTS:
        folium.Marker(point).add_to(group)


def markers_and_heat_map(group):
    HeatMap(POINTS).add_to(group)
    add_markers(group)


def markers_and_tiles(group):
    folium.TileLayer(overlay=True).add_to(group)
    add_markers(group)


def nested_markers(group):
    add_markers(folium.LayerGroup().add_to(group))


def clustered_markers(group):
    add_markers(MarkerCluster().add_to(group))


@pytest.mark.parametrize("group_class", [folium.FeatureGroup, folium.LayerGroup])
@pytest.mark.parametrize(
    "add_content",
    [
        add_markers,
        markers_and_heat_map,
        markers_and_tiles,
        nested_markers,
        clustered_markers,
    ],
)
def test_fit_overlays(driver, group_class, add_content):
    """Fit the markers in a group, whatever else is in there."""
    m = folium.Map((0, 0), zoom_start=2)
    add_content(group_class().add_to(m))
    folium.FitOverlays().add_to(m)
    folium.LayerControl().add_to(m)

    html = m.get_root().render()
    with temp_html_filepath(html) as filepath:
        driver.get_file(filepath)
        # The layer control comes after FitOverlays in the script.
        driver.wait_until(".leaflet-control-layers")
        driver.verify_js_logs()
        name = m.get_name()
        zoom = driver.execute_script(f"return {name}.getZoom();")
        expected = driver.execute_script(
            f"return {name}.getBoundsZoom({[list(p) for p in POINTS]});"
        )
        assert zoom == expected
        center = driver.execute_script(f"return {name}.getCenter();")
        assert center["lat"] == pytest.approx(40.5, abs=0.1)
        assert center["lng"] == pytest.approx(-74, abs=0.1)
