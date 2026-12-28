import folium
from folium.raster_layers import ImageOverlay
from folium.utilities import temp_html_filepath


def test_image_overlay_corners(driver):
    """Check the transformed pixels, including the independent fourth corner."""
    corners = [[12, -8], [4, 13], [-9, 6], [-5, -11]]
    m = folium.Map((1, 0), tiles=None, zoom_start=5)
    group = folium.FeatureGroup().add_to(m)
    layer = ImageOverlay([[0, 1], [1, 0]], corners=corners).add_to(group)

    with temp_html_filepath(m.get_root().render()) as filepath:
        driver.get_file(filepath)
        driver.wait_until(".leaflet-image-layer")
        errors = driver.execute_script(
            """
            const [mapName, layerName, groupName, corners] = arguments;
            const map = window[mapName], layer = window[layerName], group = window[groupName];
            const img = layer.getElement();
            function distances() {
                const matrix = new DOMMatrix(getComputedStyle(img).transform);
                const w = img.offsetWidth, h = img.offsetHeight;
                return [[0, 0], [w, 0], [w, h], [0, h]].map(([x, y], i) => {
                    const p = matrix.transformPoint(new DOMPoint(x, y));
                    const target = map.latLngToLayerPoint(corners[i]);
                    return Math.hypot(p.x / p.w - target.x, p.y / p.w - target.y);
                });
            }
            const first = distances();
            map.setView([4, 1], 6, {animate: false});
            const second = distances();
            map.removeLayer(group);
            map.addLayer(group);
            return first.concat(second, distances());
            """,
            m.get_name(),
            layer.get_name(),
            group.get_name(),
            corners,
        )
        driver.verify_js_logs()

    assert max(errors) < 1, errors
