"""
Test TimestampedWmsTileLayers
-----------------------------

"""

import pytest
from branca.colormap import LinearColormap

import folium
from folium import plugins
from folium.utilities import normalize


def test_timestamped_wms_tile_layers_respects_show():
    m = folium.Map()
    hidden = folium.WmsTileLayer(
        url="https://example.com/wms",
        layers="hidden",
        name="Hidden",
        overlay=True,
        show=False,
    ).add_to(m)
    shown = folium.WmsTileLayer(
        url="https://example.com/wms",
        layers="shown",
        name="Shown",
        overlay=True,
    ).add_to(m)
    plugins.TimestampedWmsTileLayers([hidden, shown]).add_to(m)
    folium.LayerControl().add_to(m)

    out = normalize(m._parent.render())

    def wrapped(layer):
        start = out.index(f"var {layer.get_name()} = L.timeDimension.layer.wms(")
        end = out.find("var ", start + 1)
        return out[start:end]

    assert ".addTo(" not in wrapped(hidden)
    assert f"{shown.get_name()}.addTo({m.get_name()});" in wrapped(shown)
    assert f'.addOverlay({hidden.get_name()},"Hidden");' in out


@pytest.mark.parametrize("in_group", [False, True])
def test_timestamped_wms_tile_layers_replace_original_layer(in_group):
    """The original layer would stay visible below the images of every time."""
    m = folium.Map()
    parent = folium.FeatureGroup().add_to(m) if in_group else m
    layer = folium.WmsTileLayer("https://example.com/wms", layers="a").add_to(parent)
    plugins.TimestampedWmsTileLayers(layer).add_to(m)

    out = normalize(m.get_root().render())

    name, parent_name = layer.get_name(), parent.get_name()
    original = out.index(f"var {name} = L.tileLayer.wms(")
    removed = out.index(f"{parent_name}.removeLayer(original);")
    replaced = out.index(f"var {name} = L.timeDimension.layer.wms(")
    assert original < removed < replaced
    # The time layer is added where the original layer was.
    assert out.count(f"{name}.addTo({parent_name});", original, removed) == 1
    assert out.count(f"{name}.addTo({parent_name});", replaced) == 1
    assert out.count(f"{name}.addTo(") == 2


def test_timestamped_wms_tile_layers_legend():
    """The legend of the original layer has to follow the time layer."""
    m = folium.Map()
    layer = folium.WmsTileLayer("https://example.com/wms", layers="a").add_to(m)
    LinearColormap(["red", "blue"]).add_to(layer)
    plugins.TimestampedWmsTileLayers(layer).add_to(m)

    for _ in range(2):  # rendering again should not change the order
        out = normalize(m.get_root().render())
        name = layer.get_name()
        assert out.count(f"const layer = {name};") == 1
        time_layer = out.index(f"var {name} = L.timeDimension.layer.wms(")
        assert time_layer < out.index(f"const layer = {name};")
