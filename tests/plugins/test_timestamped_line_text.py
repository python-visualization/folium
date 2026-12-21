import pytest

import folium
from folium.plugins import TimestampedGeoJson


def render_map(**kwargs):
    data = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {"type": "LineString", "coordinates": [[0, 0], [1, 1]]},
                "properties": {"times": ["2025-01-01", "2025-01-02"]},
            }
        ],
    }
    m = folium.Map()
    TimestampedGeoJson(data, **kwargs).add_to(m)
    return m.get_root().render()


def test_line_text_is_opt_in():
    html = render_map()
    assert "leaflet-textpath" not in html
    assert "layer.setText(" not in html


def test_line_text_is_applied_to_each_timed_linestring():
    html = render_map(
        line_text=" ▶ ", line_text_options={"attributes": {"fill": "red"}}
    )
    assert "leaflet-textpath@1.2.3" in html
    assert "feature.geometry.type === 'LineString'" in html
    assert "feature.geometry.coordinates.length >= 2" in html
    assert 'layer.setText(" \\u25b6 "' in html
    assert '"repeat": true' in html
    assert '"fill": "red"' in html
    assert "leaflet-textpath" not in render_map()


@pytest.mark.parametrize("line_text", ["", 3, False])
def test_invalid_line_text(line_text):
    with pytest.raises(ValueError, match="line_text"):
        render_map(line_text=line_text)
