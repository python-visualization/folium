import pytest

import folium
from folium.plugins import Geocoder


@pytest.mark.parametrize("zoom", [None, 0, 7])
def test_geocoder_zoom(zoom):
    m = folium.Map([0, 0], tiles=None)
    geocoder = Geocoder(add_marker=False, zoom=zoom).add_to(m)
    script = geocoder._template.module.script(geocoder)
    opts_name = f"geocoderOpts_{geocoder.get_name()}"

    if zoom is None:
        assert '"zoom"' not in script
    else:
        assert f'"zoom": {zoom}' in script

    collapsed = " ".join(script.split())
    assert (
        f"var zoom = {opts_name}['zoom'] != null ? {opts_name}['zoom'] : {m.get_name()}.getZoom();"
        in collapsed
    )
    assert f"{opts_name}['zoom'] ||" not in collapsed
    assert f"{m.get_name()}.setView(e.geocode.center, zoom);" in collapsed
