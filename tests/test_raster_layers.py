"""
Test raster_layers
------------------

"""

import warnings

import numpy as np
import pytest
import xyzservices

import folium
from folium.template import Template
from folium.utilities import normalize


def test_tile_layer():
    m = folium.Map([48.0, 5.0], zoom_start=6)
    layer = "https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"

    folium.raster_layers.TileLayer(
        tiles=layer, name="OpenStreetMap", attr="attribution"
    ).add_to(m)

    folium.raster_layers.TileLayer(
        tiles=layer, name="OpenStreetMap2", attr="attribution2", overlay=True
    ).add_to(m)

    folium.LayerControl().add_to(m)
    m._repr_html_()

    bounds = m.get_bounds()
    assert bounds == [[None, None], [None, None]], bounds


def test_tile_layer_zero_zoom_overrides_provider_defaults():
    provider = xyzservices.TileProvider(
        name="example",
        url="https://example.com/{z}/{x}/{y}.png",
        attribution="Example",
        min_zoom=2,
        max_zoom=12,
    )
    layer = folium.TileLayer(provider, min_zoom=0, max_zoom=0)
    assert layer.options["min_zoom"] == 0
    assert layer.options["max_zoom"] == 0
    assert layer.options["max_native_zoom"] == 0


def test_tile_layer_max_zoom_above_provider():
    # OpenStreetMap has no tiles above zoom 19, so Leaflet must scale those up.
    layer = folium.TileLayer("OpenStreetMap", max_zoom=22)
    assert layer.options["max_zoom"] == 22
    assert layer.options["max_native_zoom"] == 19

    layer = folium.TileLayer("OpenStreetMap", max_zoom=22, max_native_zoom=21)
    assert layer.options["max_native_zoom"] == 21


def test_tile_layer_zero_native_zoom():
    layer = folium.TileLayer(
        tiles="https://example.com/{z}/{x}/{y}.png", attr="Example", max_native_zoom=0
    )
    assert layer.options["max_zoom"] == 18
    assert layer.options["max_native_zoom"] == 0


def _is_working_zoom_level(zoom, tiles, session):
    """Check if the zoom level works for the given tileset."""
    url = tiles.format(s="a", x=0, y=0, z=zoom)
    response = session.get(url, timeout=5)
    if response.status_code < 400:
        return True
    return False


def test_tile_layer_url_placeholder_names():
    """Leaflet looks up a placeholder by its exact name, so don't camelize it."""
    layer = folium.TileLayer(
        tiles="https://example.com/{z}/{x}/{y}.png?access_token={access_token}",
        attr="Example",
        access_token="abc",
        max_native_zoom=5,
    )
    out = normalize(layer._template.module.script(layer, {}))
    assert '"access_token": "abc"' in out
    assert '"maxNativeZoom": 5' in out
    assert "max_native_zoom" not in out


def test_custom_tile_subdomains():
    """Test custom tile subdomains."""
    url = "http://{s}.custom_tiles.org/{z}/{x}/{y}.png"
    m = folium.Map()
    folium.TileLayer(
        tiles=url, name="subdomains2", attr="attribution", subdomains="mytilesubdomain"
    ).add_to(m)
    out = m._parent.render()
    assert "mytilesubdomain" in out


def test_tile_layer_subdomains_override_provider_defaults():
    provider = xyzservices.TileProvider(
        name="example",
        url="https://{s}.example.com/{z}/{x}/{y}.png",
        attribution="Example",
        subdomains=["origin1", "origin2"],
    )
    assert folium.TileLayer(provider).options["subdomains"] == provider.subdomains

    custom = ["cache1", "cache2"]
    assert folium.TileLayer(provider, subdomains=custom).options["subdomains"] == custom


def test_tile_layer_headers():
    m = folium.Map(tiles=None)
    for headers in ({"X-Requested-With": "my-app", "x_token": "1"}, {"a": "b"}):
        folium.TileLayer(headers=headers).add_to(m)

    out = m.get_root().render()
    # The names are not camelized.
    for pair in ('["X-Requested-With", "my-app"]', '["x_token", "1"]', '["a", "b"]'):
        assert pair in out
    assert out.count("L.TileLayer.include(") == 1
    assert out.index("L.TileLayer.include(") < out.index("L.tileLayer(")


@pytest.mark.parametrize("headers", [None, {}])
def test_tile_layer_without_headers(headers):
    m = folium.Map(tiles=folium.TileLayer(headers=headers))
    folium.WmsTileLayer("https://a.com", layers="a", headers=headers).add_to(m)
    out = m.get_root().render()
    assert "headers" not in out
    assert "L.TileLayer.include(" not in out


def test_wms():
    m = folium.Map([40, -100], zoom_start=4)
    url = "http://mesonet.agron.iastate.edu/cgi-bin/wms/nexrad/n0r.cgi"
    w = folium.raster_layers.WmsTileLayer(
        url=url,
        name="test",
        fmt="image/png",
        layers="nexrad-n0r-900913",
        attr="Weather data © 2012 IEM Nexrad",
        transparent=True,
        cql_filter="something",
    )
    w.add_to(m)
    html = m.get_root().render()

    # verify this special case wasn't converted to lowerCamelCase
    assert '"cql_filter": "something",' in html
    assert "cqlFilter" not in html

    bounds = m.get_bounds()
    assert bounds == [[None, None], [None, None]], bounds


def test_wms_option_names():
    """Leaflet options are camelized, parameters of the request are not."""
    layer = folium.WmsTileLayer(
        "https://example.com/wms",
        layers="states",
        tile_size=512,
        update_when_idle=True,
        maxZoom=9,
        sld_body="<sld/>",
        FORMAT_OPTIONS="dpi:180",
        time="2024",
        elevation=None,
        cql_filter="",
    )
    assert layer.options == {
        "layers": "states",
        "styles": "",
        "format": "image/jpeg",
        "transparent": False,
        "version": "1.1.1",
        "attribution": "",
        "tileSize": 512,
        "updateWhenIdle": True,
        "maxZoom": 9,
        "sld_body": "<sld/>",
        "FORMAT_OPTIONS": "dpi:180",
        "time": "2024",
    }


def test_wms_headers():
    m = folium.Map(tiles=None)
    folium.WmsTileLayer(
        "https://example.com/wms", layers="states", headers={"X-Requested-With": "a"}
    ).add_to(m)
    out = m.get_root().render()
    assert '"headers": {"X-Requested-With": "a"}' in out
    # Leaflet has to know the option before it creates the layer, or it goes in the URL.
    assert out.index("L.TileLayer.include(") < out.index("L.tileLayer.wms(")


def test_image_overlay():
    """Test image overlay."""
    data = [
        [[1, 0, 0, 1], [0, 0, 0, 0], [0, 0, 0, 0]],
        [[1, 1, 0, 0.5], [0, 0, 1, 1], [0, 0, 1, 1]],
    ]

    m = folium.Map()
    io = folium.raster_layers.ImageOverlay(
        data, [[0, -180], [90, 180]], mercator_project=True
    )
    io.add_to(m)
    m._repr_html_()

    out = m._parent.render()

    # Verify the URL generation.
    url = (
        "data:image/png;base64,"
        "iVBORw0KGgoAAAANSUhEUgAAAAMAAAACCAYAAACddGYaAAA"
        "AF0lEQVR42mP4z8AARFDw/z/DciC5DoQBV78H/mpWZYkAAAAASUVORK5CYII="
    )
    assert io.url == url

    # Verify the script part is okay.
    tmpl = Template("""
        var {{this.get_name()}} = L.imageOverlay(
            "{{ this.url }}",
            {{ this.bounds }},
            {{ this.options|tojavascript }}
        );
        {{ this.get_name() }}.addTo({{this._parent.get_name()}});
    """)
    assert normalize(tmpl.render(this=io)) in normalize(out)

    bounds = m.get_bounds()
    assert bounds == [[0, -180], [90, 180]], bounds


@pytest.mark.parametrize("option", ["class_name", "className"])
def test_image_overlay_pixelation_is_per_layer(option):
    m = folium.Map(tiles=None)
    bounds = [[0, 0], [1, 1]]
    folium.raster_layers.ImageOverlay(
        "https://example.com/grid.png", bounds, **{option: "grid"}
    ).add_to(m)
    folium.raster_layers.ImageOverlay(
        "https://example.com/photo.png", bounds, pixelated=False, **{option: "photo"}
    ).add_to(m)

    html = m.get_root().render()
    assert ".leaflet-image-layer {" not in html
    assert ".folium-pixelated {" in html
    assert '"className": "grid folium-pixelated"' in html
    assert '"className": "photo"' in html


def test_image_overlay_corners():
    corners = np.array([[12, -8], [4, 13], [-9, 6], [-5, -11]])
    m = folium.Map(tiles=None)
    layer = folium.raster_layers.ImageOverlay(
        "https://example.org/overlay.png",
        corners=corners,
        alt="Aerial photo",
        opacity=0.6,
        show=False,
    ).add_to(m)

    assert m.get_bounds() == [[-9, -11], [12, 13]]
    assert layer.options == {
        "alt": "Aerial photo",
        "opacity": 0.6,
        "class_name": "folium-pixelated",
    }
    html = m.get_root().render()
    assert layer.url in html
    assert f"{layer.get_name()}.addTo(" not in html

    # The standard two-corner path shouldn't need the projection code.
    plain = folium.Map(tiles=None)
    folium.raster_layers.ImageOverlay(layer.url, [[-9, -11], [12, 13]]).add_to(plain)
    assert "matrix3d" not in plain.get_root().render()


@pytest.mark.parametrize(
    "corners",
    [
        [[0, 0], [0, 1], [1, 1]],
        [[0, 0], [0, 1], [1, 1], [0, 0]],
        [[0, 0], [0, 1], [0, 2], [1, 0]],
        [[0, 0], [1, 1], [1, 0], [0, 1]],
        [[0, 0], [1, 1], [0, 2], [0.5, 1]],
        [[0, 0], [0, 1], [1, 1], [float("inf"), 0]],
    ],
)
def test_image_overlay_invalid_corners(corners):
    with pytest.raises(ValueError):
        folium.raster_layers.ImageOverlay("test.png", corners=corners)


def test_image_overlay_exclusive_positioning():
    image = [[0, 1], [1, 0]]
    corners = [[1, 0], [1, 1], [0, 1], [0, 0]]
    with pytest.raises(ValueError, match="bounds"):
        folium.raster_layers.ImageOverlay(image, [[0, 0], [1, 1]], corners=corners)
    with pytest.raises(ValueError, match="mercator_project"):
        folium.raster_layers.ImageOverlay(image, corners=corners, mercator_project=True)
    with pytest.raises(ValueError, match="bounds"):
        folium.raster_layers.ImageOverlay(image)


def test_image_overlay_mercator_project_keeps_uint8_colors():
    data = np.full((4, 3, 4), (100, 50, 200, 255), dtype="uint8")
    bounds = [[40, 0], [50, 10]]

    plain = folium.raster_layers.ImageOverlay(data, bounds)
    projected = folium.raster_layers.ImageOverlay(data, bounds, mercator_project=True)

    assert projected.url == plain.url


@pytest.mark.parametrize(
    "tiles", ["CartoDB DarkMatter", xyzservices.providers.CartoDB.DarkMatter]
)
def test_xyzservices(tiles):
    m = folium.Map([48.0, 5.0], tiles=tiles, zoom_start=6)

    folium.raster_layers.TileLayer(
        tiles=xyzservices.providers.CartoDB.Positron,
    ).add_to(m)
    folium.LayerControl().add_to(m)

    out = m._parent.render()
    assert (
        xyzservices.providers.CartoDB.DarkMatter.build_url(
            fill_subdomain=False, scale_factor="{r}"
        )
        in out
    )
    assert (
        xyzservices.providers.CartoDB.Positron.build_url(
            fill_subdomain=False, scale_factor="{r}"
        )
        in out
    )


@pytest.mark.parametrize(
    "tiles", ["CartoDB Positron", xyzservices.providers.CartoDB.Positron]
)
def test_tile_layer_api_key(tiles):
    with warnings.catch_warnings():
        warnings.simplefilter("error")  # no "API key required" warning
        layer = folium.TileLayer(tiles, api_key="my-key")
    assert layer.tiles == xyzservices.providers.CartoDB.Positron.build_url(
        fill_subdomain=False, scale_factor="{r}", apikey="my-key"
    )
    assert layer.tiles.endswith("?key=my-key")
    assert "api_key" not in layer.options
    assert "apiKey" not in layer.options


def test_tile_layer_api_key_other_placeholder_name():
    # MapBox calls its token placeholder `accessToken`, not `apikey`.
    layer = folium.TileLayer("MapBox", api_key="my-token")
    assert "access_token=my-token" in layer.tiles


def test_tile_layer_api_key_does_not_modify_provider():
    provider = xyzservices.providers.CartoDB.Positron
    folium.TileLayer(provider, api_key="my-key")
    assert provider.requires_token()


def test_tile_layer_api_key_rejects_custom_url():
    with pytest.raises(ValueError, match="custom tile URL"):
        folium.TileLayer(
            "https://{s}.example.com/{z}/{x}/{y}.png", attr="x", api_key="my-key"
        )


def test_tile_layer_api_key_rejects_provider_without_placeholder():
    with pytest.raises(ValueError, match="no API key placeholder"):
        folium.TileLayer("OpenStreetMap", api_key="my-key")


def test_tile_layer_provider_tile_size():
    # MapBox serves 512 pixel tiles. Leaflet must request them one zoom level lower.
    layer = folium.TileLayer("MapBox", api_key="my-token")
    assert layer.options["tileSize"] == 512
    assert layer.options["zoomOffset"] == -1
    # At map zoom 0 Leaflet must not request tiles of zoom -1.
    assert layer.options["minNativeZoom"] == 1


@pytest.mark.parametrize("option", [{"tile_size": 256}, {"zoomOffset": 0}])
def test_tile_layer_tile_size_overrides_provider(option):
    # One option of the user with the other of the provider would misplace the tiles.
    layer = folium.TileLayer("MapBox", api_key="my-token", **option)
    grid = {"tileSize", "tile_size", "zoomOffset", "zoom_offset", "minNativeZoom"}
    assert grid & set(layer.options) == set(option)


@pytest.mark.parametrize(
    "bounds",
    [
        [[0, 10], [30, 40]],
        [[30, 10], [0, 40]],
        [[0, 40], [30, 10]],
        [(30, 40), (0, 10)],
        np.array([[30, 10], [0, 40]]),
    ],
)
def test_overlay_bounds_from_any_two_corners(bounds):
    """Like Leaflet, accept any two opposite corners."""
    image = np.zeros((2, 2))
    for overlay in (
        folium.raster_layers.ImageOverlay(image, bounds),
        folium.raster_layers.VideoOverlay("video.mp4", bounds),
    ):
        m = folium.Map()
        overlay.add_to(m)
        folium.Marker([15, 20]).add_to(m)
        assert m.get_bounds() == [[0, 10], [30, 40]]


@pytest.mark.parametrize("origin", ["upper", "lower"])
def test_image_overlay_mercator_project_from_any_two_corners(origin):
    image = np.arange(64, dtype="uint8").reshape(8, 2, 4)
    urls = {
        folium.raster_layers.ImageOverlay(
            image, bounds, origin=origin, mercator_project=True
        ).url
        for bounds in ([[0, 10], [60, 40]], [[60, 10], [0, 40]])
    }
    assert len(urls) == 1


def test_image_overlay_mercator_resampling_nearest():
    palette = np.array(
        [
            [255, 0, 0, 255],
            [0, 255, 0, 255],
            [0, 0, 255, 255],
            [255, 255, 0, 255],
        ],
        dtype=np.uint8,
    )
    image = np.repeat(palette[:, None, :], 2, axis=1)
    bounds = [[0, 10], [80, 40]]

    nearest = folium.raster_layers.ImageOverlay(
        image, bounds, mercator_project=True, mercator_resampling="nearest"
    )
    linear = folium.raster_layers.ImageOverlay(
        image, bounds, mercator_project=True, mercator_resampling="linear"
    )
    expected = folium.utilities.image_to_url(
        folium.utilities.mercator_transform(image, (0, 80), resampling="nearest")
    )

    assert nearest.url == expected
    assert nearest.url != linear.url


def test_image_overlay_mercator_resampling_invalid():
    image = np.zeros((4, 2))
    with pytest.raises(ValueError, match="Invalid resampling method"):
        folium.raster_layers.ImageOverlay(
            image,
            [[0, 10], [60, 40]],
            mercator_project=True,
            mercator_resampling="cubic",  # type: ignore[arg-type]
        )


@pytest.mark.parametrize("mercator_project", [True, False])
@pytest.mark.parametrize("resampling", [None, "linear", "nearest"])
def test_image_overlay_preserves_positional_arguments(mercator_project, resampling):
    image = np.arange(8, dtype=np.uint8).reshape(4, 2)
    bounds = [[0, 10], [80, 40]]
    options = {} if resampling is None else {"mercator_resampling": resampling}
    positional = folium.raster_layers.ImageOverlay(
        image,
        bounds,
        "lower",
        None,
        mercator_project,
        False,
        "Raster",
        False,
        False,
        False,
        **options,
    )
    keyword = folium.raster_layers.ImageOverlay(
        image,
        bounds,
        origin="lower",
        colormap=None,
        mercator_project=mercator_project,
        pixelated=False,
        name="Raster",
        overlay=False,
        control=False,
        show=False,
        **options,
    )

    assert positional.url == keyword.url
    assert positional.pixelated is False
    assert positional.layer_name == "Raster"
    assert positional.overlay is False
    assert positional.control is False
    assert positional.show is False
    assert positional.options == keyword.options


@pytest.mark.parametrize("mercator_project", [True, False])
def test_image_overlay_invalid_origin(mercator_project):
    image = np.zeros((4, 2))
    with pytest.raises(ValueError, match="Invalid origin"):
        folium.raster_layers.ImageOverlay(
            image,
            [[0, 10], [60, 40]],
            origin="sideways",
            mercator_project=mercator_project,
        )
