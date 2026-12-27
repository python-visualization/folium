"""
Test BoatMarker
---------------

"""

import pytest

import folium
from folium import plugins
from folium.template import Template
from folium.utilities import normalize


def test_boat_marker():
    m = folium.Map([30.0, 0.0], zoom_start=3)
    bm1 = plugins.BoatMarker(
        (34, -43), heading=45, wind_heading=150, wind_speed=45, color="#8f8"
    )
    bm2 = plugins.BoatMarker(
        (46, -30), heading=-20, wind_heading=46, wind_speed=25, color="#88f"
    )

    m.add_child(bm1)
    m.add_child(bm2)
    m._repr_html_()

    out = normalize(m._parent.render())

    # We verify that the script import is present.
    script = '<script src="https://cdn.jsdelivr.net/gh/thomasbrueggemann/leaflet.boatmarker@1193728f0626ae0cc55fbbd5912893446581332f/leaflet.boatmarker.min.js"></script>'  # noqa
    assert script in out

    # We verify that the script part is correct.
    tmpl = Template("""
        var {{ this.get_name() }} = L.boatMarker(
            {{ this.location|tojson }},
            {{ this.options|tojavascript }}
        ).addTo({{ this._parent.get_name() }});
        {{ this.get_name() }}.setHeadingWind(
            {{ this.heading }},
            {{ this.wind_speed }},
            {{ this.wind_heading }}
        );
    """)

    assert normalize(tmpl.render(this=bm1)) in out
    assert normalize(tmpl.render(this=bm2)) in out

    bounds = m.get_bounds()
    assert bounds == [[34, -43], [46, -30]], bounds


def test_boat_marker_with_no_wind_speed_or_heading():
    m = folium.Map([30.0, 0.0], zoom_start=3)
    bm1 = plugins.BoatMarker((34, -43), heading=45, color="#8f8")
    m.add_child(bm1)

    out = normalize(m._parent.render())

    # We verify that the script part is correct.
    tmpl = Template("""
        var {{ this.get_name() }} = L.boatMarker(
            {{ this.location|tojson }},
            {{ this.options|tojavascript }}
        ).addTo({{ this._parent.get_name() }});
        {{ this.get_name() }}.setHeading({{ this.heading }});
    """)

    assert normalize(tmpl.render(this=bm1)) in out


def test_boat_marker_and_marker_cluster_load_both_scripts():
    m = folium.Map()
    plugins.MarkerCluster().add_to(m)
    plugins.BoatMarker((34, -43)).add_to(m)

    html = m.get_root().render()

    assert "leaflet.markercluster.js" in html
    assert "leaflet.boatmarker.min.js" in html


@pytest.mark.parametrize("tooltip", ["Harbor", folium.Tooltip("Harbor", sticky=False)])
def test_boat_marker_binds_tooltip(tooltip):
    m = folium.Map()
    boat = plugins.BoatMarker((34, -43), tooltip=tooltip, color="blue").add_to(m)
    out = normalize(m.get_root().render())

    assert f"{boat.get_name()}.bindTooltip(" in out
    assert "Harbor" in out
    assert "tooltip" not in boat.options
    assert boat.options["color"] == "blue"
