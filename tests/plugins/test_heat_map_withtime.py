"""
Test HeatMapWithTime
------------
"""

import shutil
import subprocess
from collections import defaultdict

import numpy as np
import pytest

import folium
from folium import plugins
from folium.template import Template
from folium.utilities import normalize


def test_heat_map_with_time():
    np.random.seed(3141592)
    initial_data = np.random.normal(size=(100, 2)) * np.array([[1, 1]]) + np.array(
        [[48, 5]]
    )
    move_data = np.random.normal(size=(100, 2)) * 0.01
    data = [(initial_data + move_data * i).tolist() for i in range(100)]
    m = folium.Map([48.0, 5.0], zoom_start=6)
    hm = plugins.HeatMapWithTime(data).add_to(m)

    out = normalize(m._parent.render())

    # We verify that the script imports are present.
    script = '<script src="https://cdn.jsdelivr.net/npm/leaflet-timedimension@1.1.1/dist/leaflet.timedimension.min.js"></script>'  # noqa
    assert script in out
    script = '<script src="https://cdn.jsdelivr.net/gh/python-visualization/folium/folium/templates/pa7_hm.min.js"></script>'  # noqa
    assert script in out
    script = '<script src="https://cdn.jsdelivr.net/gh/python-visualization/folium/folium/templates/pa7_leaflet_hm.min.js"></script>'  # noqa
    assert script in out
    script = '<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/leaflet-timedimension@1.1.1/dist/leaflet.timedimension.control.css"/>'  # noqa
    assert script in out

    # We verify that the script part is correct.
    tmpl = Template("""
        var times = {{this.times}};

        var {{this.get_name()}}_timeDimension = L.timeDimension(
            {times : times, currentTime: new Date({{this.start_index + 1}})}
        );
        {{this._parent.get_name()}}.timeDimension = {{this.get_name()}}_timeDimension;

        var {{this._control_name}} = new L.Control.TimeDimensionHeatMap({{ this.index|tojson }}, {
            timeDimension: {{this.get_name()}}_timeDimension,
            autoPlay: {{this.auto_play}},
            backwardButton: {{this.backward_button}},
            displayDate: {{this.display_index}},
            forwardButton: {{this.forward_button}},
            limitMinimumRange: {{this.limit_minimum_range}},
            limitSliders: {{this.limit_sliders}},
            loopButton: {{this.loop_button}},
            maxSpeed: {{this.max_speed}},
            minSpeed: {{this.min_speed}},
            playButton: {{this.play_button}},
            playReverseButton: {{this.play_reverse_button}},
            position: "{{this.position}}",
            speedSlider: {{this.speed_slider}},
            speedStep: {{this.speed_step}},
            styleNS: "{{this.style_NS}}",
            timeSlider: {{this.time_slider}},
            timeSliderDragUpdate: {{this.time_slider_drag_update}},
            timeSteps: {{this.index_steps}}
            })
            .addTo({{this._parent.get_name()}});

            var {{this.get_name()}} = new TDHeatmap({{ this.data|tojson }},
            {timeDimension: {{this.get_name()}}_timeDimension,
            pane: {{ this.pane|tojson }},
            heatmapOptions: {
                    radius: {{this.radius}},
                    blur: {{this.blur}},
                    minOpacity: {{this.min_opacity}},
                    maxOpacity: {{this.max_opacity}},
                    scaleRadius: {{this.scale_radius}},
                    useLocalExtrema: {{this.use_local_extrema}},
                    defaultWeight: 1,
                    {% if this.gradient %}gradient: {{ this.gradient }}{% endif %}
                }
            });
            {{ this.get_name() }}.addTo({{ this._parent.get_name() }});
    """)

    assert normalize(tmpl.render(this=hm)) in out


def test_heat_map_with_time_bounds():
    data = [
        [[50.0, 4.0], [51.0, 5.0]],
        [[48.0, 3.0, 0.5], [52.0, 6.0]],
        [],
    ]
    m = folium.Map()
    folium.Marker([49.0, 7.0]).add_to(m)
    hm = plugins.HeatMapWithTime(data).add_to(m)

    assert hm.get_bounds() == [[48.0, 3.0], [52.0, 6.0]]
    assert m.get_bounds() == [[48.0, 3.0], [52.0, 7.0]]


@pytest.mark.parametrize(
    "data",
    [
        [[[np.nan, 5.0]]],
        [[[48.0, 5.0]], [[49.0, 6.0], [50.0, np.inf, 0.5]]],
        [[[48.0]]],
        [[[48.0, 5.0]], [[49.0, 6.0, 0.5, 1.0]]],
        [np.array([[48.0, 5.0, 0.5, 1.0]])],
        [[[48.0, 5.0]], [[49.0, 6.0, np.nan]]],
        [[[48.0, 5.0, np.inf]]],
        [[[48.0, 5.0, -np.inf]]],
    ],
)
def test_heat_map_with_time_invalid_location(data):
    with pytest.raises(ValueError):
        plugins.HeatMapWithTime(data)


def test_heat_map_with_time_in_feature_group():
    m = folium.Map()
    group = folium.FeatureGroup().add_to(m)
    hm = plugins.HeatMapWithTime([[[48.0, 5.0]]]).add_to(group)

    out = normalize(m._parent.render())
    dimension = f"{hm.get_name()}_timeDimension"
    assert f"{m.get_name()}.timeDimension = {dimension};" in out
    assert f"timeSteps: 1}}).addTo({m.get_name()});" in out
    assert f"{hm.get_name()}.addTo({group.get_name()});" in out


def test_heat_map_with_time_uses_its_own_time_dimension():
    m = folium.Map()
    layers = [
        plugins.HeatMapWithTime([[[48.0, 5.0]]] * n, show=False).add_to(m)
        for n in (2, 3)
    ]

    out = normalize(m._parent.render())
    for hm in layers:
        dimension = f"{hm.get_name()}_timeDimension"
        assert f"var {dimension} = L.timeDimension(" in out
        # once in the options of the control and once in those of the layer
        assert out.count(f"{{timeDimension: {dimension},") == 2


@pytest.mark.parametrize("start_index, expected", [(0, 1), (5, 6), (-1, 10)])
@pytest.mark.parametrize("container", [list, np.array])
def test_heat_map_with_time_start_index(start_index, expected, container):
    data = container([[[48.0, 5.0]] for _ in range(10)])
    m = folium.Map()
    hm = plugins.HeatMapWithTime(data, start_index=start_index).add_to(m)

    out = normalize(m._parent.render())
    assert f"currentTime: new Date({expected})" in out
    assert hm.start_index == expected - 1


@pytest.mark.parametrize("start_index", [10, -11])
def test_heat_map_with_time_start_index_out_of_range(start_index):
    data = [[[48.0, 5.0]] for _ in range(10)]
    with pytest.raises(ValueError, match="start_index"):
        plugins.HeatMapWithTime(data, start_index=start_index)


def test_heat_map_with_time_numpy_and_pandas_input():
    pd = pytest.importorskip("pandas")
    data = np.array([[[48.0, 5.0], [49.0, 6.0]], [[48.5, 5.5], [49.5, 6.5]]])
    index = pd.to_datetime(["2020-01-01", "2020-01-02"])
    m = folium.Map()
    hm = plugins.HeatMapWithTime(data, index=index).add_to(m)

    out = normalize(m._parent.render())

    expected_data = "[[[48.0,5.0],[49.0,6.0]],[[48.5,5.5],[49.5,6.5]]]"
    assert f"new TDHeatmap({expected_data}," in out
    expected_index = '["2020-01-01 00:00:00","2020-01-02 00:00:00"]'
    assert f"new L.Control.TimeDimensionHeatMap({expected_index}," in out
    assert hm.get_bounds() == [[48.0, 5.0], [49.5, 6.5]]

    frames = [
        pd.DataFrame({"lat": [48.0, 49.0], "lng": [5.0, 6.0], "w": [0.5, 1.0]}),
        pd.DataFrame({"lat": [50.0], "lng": [7.0], "w": [0.2]}),
    ]
    hm = plugins.HeatMapWithTime(frames).add_to(m)
    out = normalize(m._parent.render())
    expected_data = "[[[48.0,5.0,0.5],[49.0,6.0,1.0]],[[50.0,7.0,0.2]]]"
    assert f"new TDHeatmap({expected_data}," in out


@pytest.mark.parametrize("pane", ["overlayPane", "heatmap"])
def test_heat_map_with_time_pane(pane):
    data = [[[48.0, 5.0]], [[48.1, 5.1]]]
    m = folium.Map()
    if pane != "overlayPane":
        folium.map.CustomPane(pane, z_index=450).add_to(m)
    hm = plugins.HeatMapWithTime(data, pane=pane).add_to(m)

    out = normalize(m._parent.render())
    assert hm.pane == pane
    assert f'pane: "{pane}",heatmapOptions:' in out
    assert "new PanedHeatmapOverlay(heatmapCfg,options.pane)" in out


@pytest.mark.parametrize(
    "gradient",
    [
        {0.4: "blue", 1.0: "red"},
        defaultdict(dict, {0.4: "blue", 1.0: "red"}),
        dict(zip(np.array([0.4, 1.0]), ["blue", "red"])),
    ],
    ids=["dict", "defaultdict", "numpy keys"],
)
def test_heat_map_with_time_gradient(gradient):
    m = folium.Map()
    plugins.HeatMapWithTime([[[48.0, 5.0]]], gradient=gradient).add_to(m)
    out = normalize(m._parent.render())
    assert 'gradient: {0.4: "blue",1.0: "red",}' in out


@pytest.mark.skipif(shutil.which("node") is None, reason="requires Node.js")
def test_heat_map_with_time_without_frames():
    header = plugins.HeatMapWithTime([])._template.module.header()
    get_data = header[
        header.index("_getDataForTime: function") : header.index(
            "L.Control.TimeDimension"
        )
    ]
    check = f"""
        const assert = require("assert");
        const extend = (methods) => methods;
        const layer = extend({{ {get_data}
        Object.assign(layer, {{data: [], _currentTimeData: {{}}, fire() {{}}}});
        layer._getDataForTime(1);
        assert.deepStrictEqual(layer._currentTimeData.data, []);
    """
    subprocess.run(["node"], input=check, text=True, check=True)
