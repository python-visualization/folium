import pytest

import folium
from folium.plugins import Geocoder
from folium.utilities import normalize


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


@pytest.mark.parametrize("key", ["geocodingQueryParams", "geocoding_query_params"])
def test_geocoder_keeps_query_param_names(key):
    """The provider's API defines these names, so don't camelize them."""
    provider_options = {
        "service_url": "https://example.com/",
        key: {"exclude_place_ids": "123"},
        "reverseQueryParams": {"polygon_geojson": 1},
    }
    m = folium.Map([0, 0], tiles=None)
    Geocoder(provider_options=provider_options).add_to(m)
    out = normalize(m.get_root().render())

    assert '"geocodingQueryParams": {"exclude_place_ids": "123",}' in out
    assert '"reverseQueryParams": {"polygon_geojson": 1,}' in out
    # Names of plugin options are still camelized.
    assert '"serviceUrl": "https://example.com/"' in out
    assert provider_options[key] == {"exclude_place_ids": "123"}


def test_geocoder_keeps_here_credential_names():
    m = folium.Map([0, 0], tiles=None)
    Geocoder(
        provider="here", provider_options={"app_id": "my-id", "app_code": "my-code"}
    ).add_to(m)
    out = normalize(m.get_root().render())

    assert '"app_id": "my-id"' in out
    assert '"app_code": "my-code"' in out
