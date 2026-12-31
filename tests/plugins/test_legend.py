import pytest

import folium
from folium.plugins import Legend
from folium.utilities import normalize


def test_legend():
    m = folium.Map()
    legend = Legend({"Park": "green", "Water": "#3388ff"}, "Land use", "topleft")
    legend.add_to(m)
    output = normalize(m.get_root().render())
    assert 'position: "topleft"' in output
    assert 'const title = "Land use";' in output
    assert '[["Park","green"],["Water","#3388ff"]]' in output
    assert f"{legend.get_name()}.addTo({m.get_name()});" in output


def test_legend_of_layer_follows_the_layer():
    m = folium.Map()
    group = folium.FeatureGroup("Parks").add_to(m)
    legend = Legend([("Park", "green")]).add_to(group)
    output = normalize(m.get_root().render())
    assert f'{group.get_name()}.on("add",function()' in output
    assert f'{group.get_name()}.on("remove",function()' in output
    assert f"{legend.get_name()}.addTo({group.get_name()});" not in output


def test_legend_escapes_text():
    m = folium.Map()
    Legend({"</script><b>": "red"}, title="<i>").add_to(m)
    output = m.get_root().render()
    assert "</script><b>" not in output
    assert "<i>" not in output


def test_legend_labels_can_be_numbers():
    assert Legend({1: "red", 2.5: "blue"}).colors == [("1", "red"), ("2.5", "blue")]


@pytest.mark.parametrize("kwargs", [{"position": "center"}, {"shape": "star"}])
def test_legend_invalid_arguments(kwargs):
    with pytest.raises(ValueError, match="must be one of"):
        Legend({"Park": "green"}, **kwargs)
