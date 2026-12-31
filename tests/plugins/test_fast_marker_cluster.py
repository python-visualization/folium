"""
Test FastMarkerCluster
----------------------
"""

import numpy as np
import pandas as pd
import pytest

import folium
from folium.plugins import FastMarkerCluster
from folium.template import Template
from folium.utilities import normalize


def test_fast_marker_cluster():
    n = 100
    np.random.seed(seed=26082009)
    data = np.array(
        [
            np.random.uniform(low=35, high=60, size=n),
            np.random.uniform(low=-12, high=30, size=n),
        ]
    ).T
    m = folium.Map([45.0, 3.0], zoom_start=4)
    mc = FastMarkerCluster(data).add_to(m)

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

    # Verify the script part is okay.
    tmpl = Template("""
        var {{ this.get_name() }} = (function(){
            {{ this.callback }}

            var data = {{ this.data|tojson }};
            var cluster = L.markerClusterGroup({{ this.options|tojavascript }});
            {%- if this.icon_create_function is not none %}
            cluster.options.iconCreateFunction =
                {{ this.icon_create_function.strip() }};
            {%- endif %}

            for (var i = 0; i < data.length; i++) {
                var row = data[i];
                var marker = callback(row);
                marker.addTo(cluster);
            }

            return cluster;
        })();
    """)
    expected = normalize(tmpl.render(this=mc))
    assert expected in out


def test_fast_marker_cluster_bounds():
    m = folium.Map()
    # Callback data can itself look like a coordinate pair.
    FastMarkerCluster([[52, 4, "a"], [48, 11, [0, 90]], [50, -1, "c"]]).add_to(m)
    assert m.get_bounds() == [[48, -1], [52, 11]]


@pytest.mark.parametrize(
    "case",
    [
        np.array([[0, 5, 1], [1, 6, 1], [2, 7, 0.5]]),
        [[0, 5, "red"], (1, 6, "blue"), [2, 7, {"this": "also works"}]],
        pd.DataFrame(
            [[0, 5, "red"], [1, 6, "blue"], [2, 7, "something"]],
            columns=["lat", "lng", "color"],
        ),
    ],
)
def test_fast_marker_cluster_data(case):
    data = FastMarkerCluster(case).data
    assert isinstance(data, list)
    assert len(data) == 3
    for i in range(len(data)):
        assert isinstance(data[i], list)
        assert len(data[i]) == 3
        assert data[i][0] == float(i)
        assert data[i][1] == float(i + 5)


def test_fast_marker_cluster_icon_create_function_jscode():
    m = folium.Map()
    icon = folium.JsCode("function(cluster) { return 'my-icon'; }")
    FastMarkerCluster([[1, 1]], icon_create_function=icon).add_to(m)
    assert "return 'my-icon';" in m.get_root().render()
