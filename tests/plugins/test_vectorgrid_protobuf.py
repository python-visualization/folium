"""
Test VectorGridProtobuf
---------------
"""

import json

import folium
from folium.plugins import VectorGridProtobuf
from folium.utilities import JsCode, normalize


def test_vectorgrid():
    m = folium.Map(location=(30, 20), zoom_start=4)
    url = "https://free-{s}.tilehosting.com/data/v3/{z}/{x}/{y}.pbf?token={token}"
    vc = VectorGridProtobuf(url, "test").add_to(m)
    out = normalize(m._parent.render())

    expected = normalize(VectorGridProtobuf._template.render(this=vc))
    assert expected in out

    script = f'<script src="{VectorGridProtobuf.default_js[0][1]}"></script>'
    assert script in out
    assert url in out
    assert "L.vectorGrid.protobuf" in out


def test_vectorgrid_str_options():
    m = folium.Map(location=(30, 20), zoom_start=4)
    url = "https://free-{s}.tilehosting.com/data/v3/{z}/{x}/{y}.pbf?token={token}"
    options = """{
        "subdomain": "test",
        "token": "test_token",
        "vectorTileLayerStyles": {
            "all": {
                "fill": true,
                "weight": 1,
                "fillColor": "green",
                "color": "black",
                "fillOpacity": 0.6,
                "opacity": 0.6
                }
            }
        }"""

    vc = VectorGridProtobuf(url, "test", options)
    m.add_child(vc)

    dict_options = json.loads(options)

    out = normalize(m._parent.render())
    script = f'<script src="{VectorGridProtobuf.default_js[0][1]}"></script>'

    assert script in out
    assert url in out
    assert "L.vectorGrid.protobuf" in out
    assert '"token": "test_token"' in out
    assert '"subdomain": "test"' in out

    for k, v in dict_options["vectorTileLayerStyles"]["all"].items():
        if type(v) == bool:
            assert f'"{k}": {str(v).lower()}' in out
            continue
        if type(v) == str:
            assert f'"{k}": "{v}"' in out
            continue

        assert f'"{k}": {v}' in out


def test_vectorgrid_dict_options():
    m = folium.Map(location=(30, 20), zoom_start=4)
    url = "https://free-{s}.tilehosting.com/data/v3/{z}/{x}/{y}.pbf?token={token}"
    options = {
        "subdomain": "test",
        "token": "test_token",
        "vectorTileLayerStyles": {
            "all": {
                "fill": True,
                "weight": 1,
                "fillColor": "grey",
                "color": "purple",
                "fillOpacity": 0.3,
                "opacity": 0.6,
            }
        },
    }

    vc = VectorGridProtobuf(url, "test", options)
    m.add_child(vc)

    out = normalize(m._parent.render())
    script = f'<script src="{VectorGridProtobuf.default_js[0][1]}"></script>'

    assert script in out
    assert url in out
    assert "L.vectorGrid.protobuf" in out
    assert '"token": "test_token"' in out
    assert '"subdomain": "test"' in out

    for k, v in options["vectorTileLayerStyles"]["all"].items():
        if type(v) == bool:
            assert f'"{k}": {str(v).lower()}' in out
            continue
        if type(v) == str:
            assert f'"{k}": "{v}"' in out
            continue

        assert f'"{k}": {v}' in out


def test_vectorgrid_dict_options_keep_layer_names():
    """Layer names have to match the names in the tiles, so don't camelize them."""
    m = folium.Map()
    options = {
        "max_native_zoom": 14,
        "vectorTileLayerStyles": {
            "water_name": [],
            "mountain_peak": {"fill_color": "green"},
            "place": JsCode("function(properties, zoom) { return []; }"),
            JsCode('["land_" + "use"]'): [],
        },
    }
    VectorGridProtobuf("https://example.com/{z}/{x}/{y}.pbf", "test", options).add_to(m)
    out = normalize(m.get_root().render())

    assert '"water_name": []' in out
    assert '"mountain_peak": {"fillColor": "green",}' in out
    assert '"place": function(properties,zoom) { return []; }' in out
    assert '["land_" + "use"]: []' in out
    # Option names are still camelized.
    assert '"maxNativeZoom": 14' in out


def test_vectorgrid_url_placeholder_names():
    """Leaflet looks up a placeholder by its exact name, so don't camelize it."""
    m = folium.Map()
    url = "https://example.com/{z}/{x}/{y}.pbf?access_token={access_token}"
    VectorGridProtobuf(url, "test", {"access_token": "abc"}).add_to(m)
    out = normalize(m.get_root().render())
    assert '"access_token": "abc"' in out


def test_vectorgrid_url_with_quote():
    m = folium.Map()
    url = "https://example.com/{z}/{x}/{y}.pbf?name=O'Neil"
    VectorGridProtobuf(url, "test").add_to(m)
    out = m.get_root().render()
    assert r'"https://example.com/{z}/{x}/{y}.pbf?name=O\u0027Neil"' in out
