"""
Test MarkerCluster
------------------
"""

import numpy as np
import pandas as pd
import pytest

import folium
from folium import plugins
from folium.template import Template
from folium.utilities import normalize


def test_marker_cluster():
    N = 100
    np.random.seed(seed=26082009)
    data = np.array(
        [
            np.random.uniform(low=35, high=60, size=N),  # Random latitudes.
            np.random.uniform(low=-12, high=30, size=N),  # Random longitudes.
        ]
    ).T
    m = folium.Map([45.0, 3.0], zoom_start=4)
    mc = plugins.MarkerCluster(data).add_to(m)

    tmpl_for_expected = Template("""
        var {{this.get_name()}} = L.markerClusterGroup(
            {{ this.options|tojavascript }}
        );
        {%- if this.icon_create_function is not none %}
            {{ this.get_name() }}.options.iconCreateFunction =
                {{ this.icon_create_function.strip() }};
            {%- endif %}

        {% for marker in this._children.values() %}
            var {{marker.get_name()}} = L.marker(
                {{ marker.location|tojson }}, {}
            ).addTo({{this.get_name()}});
        {% endfor %}

        {{ this.get_name() }}.addTo({{ this._parent.get_name() }});
    """)
    expected = normalize(tmpl_for_expected.render(this=mc))

    out = normalize(m._parent.render())

    # We verify that imports
    assert (
        '<script src="https://cdnjs.cloudflare.com/ajax/libs/leaflet.markercluster/1.1.0/leaflet.markercluster.js"></script>'  # noqa
        in out
    )  # noqa
    assert (
        '<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/leaflet.markercluster/1.1.0/MarkerCluster.css"/>'  # noqa
        in out
    )  # noqa
    assert (
        '<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/leaflet.markercluster/1.1.0/MarkerCluster.Default.css"/>'  # noqa
        in out
    )  # noqa

    assert expected in out

    bounds = m.get_bounds()
    np.testing.assert_allclose(
        bounds,
        [
            [35.147332572663785, -11.520684337300109],
            [59.839718052359274, 29.94931046497927],
        ],
    )


def test_marker_cluster_pairs_options_by_position():
    popups = [folium.Popup("first"), folium.Popup("second")]
    icons = [folium.Icon(color="red"), folium.Icon(color="blue")]
    cluster = plugins.MarkerCluster(
        [[1, 2], [3, 4]],
        popups=pd.Series(popups, index=[10, 20]),
        icons=np.array(icons, dtype=object),
    )

    first, second = cluster._children.values()
    assert list(first._children.values()) == [icons[0], popups[0]]
    assert list(second._children.values()) == [icons[1], popups[1]]


def test_marker_cluster_popup_array_without_icons():
    cluster = plugins.MarkerCluster(
        [[1, 2], [3, 4]], popups=np.array(["first", None], dtype=object)
    )
    first, second = cluster._children.values()
    assert isinstance(next(iter(first._children.values())), folium.Popup)
    assert not second._children


@pytest.mark.parametrize("options", [{"icons": [None]}, {"popups": [None] * 3}])
def test_marker_cluster_requires_one_option_per_location(options):
    with pytest.raises(ValueError, match="zip"):
        plugins.MarkerCluster([[1, 2], [3, 4]], **options)


def test_marker_cluster_icon_create_function_jscode():
    m = folium.Map()
    icon = folium.JsCode("function(cluster) { return 'my-icon'; }")
    plugins.MarkerCluster([[1, 1]], icon_create_function=icon).add_to(m)
    assert "return 'my-icon';" in m.get_root().render()
