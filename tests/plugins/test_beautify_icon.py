"""
Test BeautifyIcon
---------------

"""

import folium
from folium import plugins
from folium.template import Template
from folium.utilities import normalize


def test_beautify_icon():
    m = folium.Map([30.0, 0.0], zoom_start=3)
    # BeautifyIcons
    ic1 = plugins.BeautifyIcon(
        icon="plane", border_color="#b3334f", text_color="#b3334f"
    )
    ic2 = plugins.BeautifyIcon(
        border_color="#00ABDC",
        text_color="#00ABDC",
        number=10,
        inner_icon_style="margin-top:0;",
    )

    # Markers, add icons as keyword argument
    bm1 = folium.Marker(location=[46, -122], popup="Portland, OR", icon=ic1).add_to(m)

    bm2 = folium.Marker(location=[50, -121], icon=ic2).add_to(m)

    m.add_child(bm1)
    m.add_child(bm2)
    m._repr_html_()

    out = normalize(m._parent.render())

    # We verify that the script import is present.
    script = '<script src="https://cdn.jsdelivr.net/gh/marslan390/BeautifyMarker@55e0436a7fbbfc7d72dcad722a9b3058e0459f9d/leaflet-beautify-marker-icon.min.js"></script>'  # noqa
    assert script in out

    # We verify that the css import is present.
    css = '<link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/marslan390/BeautifyMarker@55e0436a7fbbfc7d72dcad722a9b3058e0459f9d/leaflet-beautify-marker-icon.min.css"/>'  # noqa
    assert css in out

    # We verify that the Beautiful Icons are rendered correctly.
    tmpl = Template("""
                var {{this.get_name()}} = new L.BeautifyIcon.icon({{ this.options|tojavascript }});
            """)  # noqa

    assert normalize(tmpl.render(this=ic1)) in out
    assert normalize(tmpl.render(this=ic2)) in out
    assert f"{bm1.get_name()}.setIcon({ic1.get_name()});" in out
    assert f"{bm2.get_name()}.setIcon({ic2.get_name()});" in out


def test_beautify_icon_shared_by_markers():
    m = folium.Map()
    icon = plugins.BeautifyIcon(number=1)
    markers = [folium.Marker([i, i], icon=icon).add_to(m) for i in range(2)]

    out = normalize(m.get_root().render())

    for marker in markers:
        set_icon = f"{marker.get_name()}.setIcon({icon.get_name()});"
        assert out.count(set_icon) == 1
        assert out.index(f"var {marker.get_name()} =") < out.index(set_icon)


def test_beautify_icon_add_to_marker():
    m = folium.Map()
    marker = folium.Marker([0, 0]).add_to(m)
    icon = plugins.BeautifyIcon(icon="plane").add_to(marker)

    out = normalize(m.get_root().render())

    assert out.count(f"{marker.get_name()}.setIcon({icon.get_name()});") == 1
