import pytest

from folium import Map
from folium.plugins import TimestampedGeoJson


def render(**kwargs):
    layer = TimestampedGeoJson({"type": "FeatureCollection", "features": []}, **kwargs)
    return layer, layer.add_to(Map()).get_root().render()


def test_date_display_is_opt_in():
    _, html = render()
    assert "_dateControl" not in html


def test_date_display_renders_format_and_position():
    layer, html = render(
        date_display_format="YYYY", date_display_position="bottomright"
    )
    assert f"{layer.get_name()}_dateControl" in html
    assert 'position: "bottomright"' in html
    assert '"YYYY"' in html
    assert ".on('timeload', update)" in html
    assert ".off('timeload', this._updateDateDisplay)" in html


@pytest.mark.parametrize(
    "kwargs, error",
    [
        ({"date_display_position": "middle"}, ValueError),
        ({"date_display_format": 2026}, TypeError),
    ],
)
def test_date_display_rejects_invalid_options(kwargs, error):
    with pytest.raises(error):
        TimestampedGeoJson({}, **kwargs)
