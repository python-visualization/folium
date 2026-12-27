"""
Test GeoMan
----------------

"""

import pytest

import folium
from folium import plugins
from folium.template import Template
from folium.utilities import normalize


def test_geoman():
    m = folium.Map([47, 3], zoom_start=1)
    fs = plugins.GeoMan().add_to(m)

    out = normalize(m._parent.render())

    # verify that the GeoMan plugin was added to
    # the map
    tmpl = Template("""
        {{this.get_name()}}.addControls(
            {{this.options|tojavascript}}
        )
    """)

    assert normalize(tmpl.render(this=fs)) in out


def _render_method_call(geoman):
    call = list(geoman._children.values())[-1]
    return normalize(call._template.module.script(call, {}))


@pytest.mark.parametrize("mode", ["rotate", "rotation"])
@pytest.mark.parametrize("action", ["enable", "disable"])
def test_geoman_global_rotate_mode(action, mode):
    geoman = plugins.GeoMan()
    getattr(geoman, f"{action}_global_{mode}_mode")()

    # Leaflet-Geoman has no `enableGlobalRotationMode`
    expected = f"{geoman.get_name()}.{action}GlobalRotateMode("
    assert _render_method_call(geoman).startswith(expected)


def test_geoman_set_path_options():
    geoman = plugins.GeoMan()
    geoman.set_path_options(color="red", fill_opacity=0.5)

    expected = Template("""
        {{ this.get_name() }}.setPathOptions(
            {{ {"color": "red", "fillOpacity": 0.5}|tojavascript }},
            {{ {}|tojavascript }}
        );
    """).render(this=geoman)
    assert _render_method_call(geoman) == normalize(expected)


def test_geoman_set_path_options_with_modifier():
    geoman = plugins.GeoMan()
    geoman.set_path_options(
        color="red", options_modifier={"ignore_shapes": ["Circle"], "merge": True}
    )

    # the modifier is the second argument, not one of the path options
    expected = Template("""
        {{ this.get_name() }}.setPathOptions(
            {{ {"color": "red"}|tojavascript }},
            {{ {"ignoreShapes": ["Circle"], "merge": True}|tojavascript }}
        );
    """).render(this=geoman)
    assert _render_method_call(geoman) == normalize(expected)
