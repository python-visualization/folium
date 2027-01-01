"""
Test TimestampedGeoJson
-----------------------

"""

import json
import os
import shutil
import subprocess
from collections import OrderedDict

import numpy as np
import pytest

import folium
from folium import plugins
from folium.template import Template
from folium.utilities import normalize


def test_timestamped_geo_json():
    coordinates = [
        [
            [
                [lon - 8 * np.sin(theta), -47 + 6 * np.cos(theta)]
                for theta in np.linspace(0, 2 * np.pi, 25)
            ],
            [
                [lon - 4 * np.sin(theta), -47 + 3 * np.cos(theta)]
                for theta in np.linspace(0, 2 * np.pi, 25)
            ],
        ]
        for lon in np.linspace(-150, 150, 7)
    ]
    data = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {
                    "type": "Point",
                    "coordinates": [0, 0],
                },
                "properties": {"times": [1435708800000 + 12 * 86400000]},
            },
            {
                "type": "Feature",
                "geometry": {
                    "type": "MultiPoint",
                    "coordinates": [[lon, -25] for lon in np.linspace(-150, 150, 49)],
                },
                "properties": {
                    "times": [
                        1435708800000 + i * 86400000 for i in np.linspace(0, 25, 49)
                    ]
                },
            },
            {
                "type": "Feature",
                "geometry": {
                    "type": "LineString",
                    "coordinates": [[lon, 25] for lon in np.linspace(-150, 150, 25)],
                },
                "properties": {
                    "times": [
                        1435708800000 + i * 86400000 for i in np.linspace(0, 25, 25)
                    ],
                    "style": {"color": "red"},
                },
            },
            {
                "type": "Feature",
                "geometry": {
                    "type": "MultiLineString",
                    "coordinates": [
                        [
                            [lon - 4 * np.sin(theta), 47 + 3 * np.cos(theta)]
                            for theta in np.linspace(0, 2 * np.pi, 25)
                        ]
                        for lon in np.linspace(-150, 150, 13)
                    ],
                },
                "properties": {
                    "times": [
                        1435708800000 + i * 86400000 for i in np.linspace(0, 25, 13)
                    ]
                },
            },
            {
                "type": "Feature",
                "geometry": {
                    "type": "MultiPolygon",
                    "coordinates": coordinates,
                },
                "properties": {
                    "times": [
                        1435708800000 + i * 86400000 for i in np.linspace(0, 25, 7)
                    ]
                },
            },
        ],
    }

    m = folium.Map([47, 3], zoom_start=1)
    tgj = plugins.TimestampedGeoJson(data).add_to(m)

    out = normalize(m._parent.render())

    # Verify the imports.
    assert (
        '<script src="https://cdnjs.cloudflare.com/ajax/libs/jquery/3.7.1/jquery.min.js"></script>'
        in out
    )
    assert (
        '<script src="https://cdnjs.cloudflare.com/ajax/libs/jqueryui/1.10.2/jquery-ui.min.js"></script>'
        in out
    )
    assert (
        '<script src="https://cdn.jsdelivr.net/npm/iso8601-js-period@0.2.1/iso8601.min.js"></script>'
        in out
    )
    assert (
        '<script src="https://cdn.jsdelivr.net/npm/leaflet-timedimension@1.1.1/dist/leaflet.timedimension.min.js"></script>'  # noqa
        in out
    )  # noqa
    assert (
        '<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/highlight.js/8.4/styles/default.min.css"/>'
        in out
    )  # noqa
    assert (
        '<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/leaflet-timedimension@1.1.1/dist/leaflet.timedimension.control.css"/>'  # noqa
        in out
    )  # noqa
    assert (
        '<script src="https://cdnjs.cloudflare.com/ajax/libs/moment.js/2.18.1/moment.min.js"></script>'
        in out
    )

    # Verify that the script is okay.
    tmpl = Template("""
        L.Control.TimeDimensionCustom = L.Control.TimeDimension.extend({
            _getDisplayMoment: function(date) {
                var times = this._timeDimension.getAvailableTimes();
                if (this._displayTimes !== times) {
                    // Keep dates without a time on the same day in every time zone.
                    this._displayTimes = times;
                    this._wholeDays = times.every(time => time % 86400000 === 0);
                }
                return this._wholeDays ? moment.utc(date) : moment(date);
            },
            _getDisplayDateFormat: function(date){
                var newdate = this._getDisplayMoment(date);
                return newdate.format({{ this.date_options|tojson }});
            }
        });
        {{this._parent.get_name()}}.timeDimension = L.timeDimension(
            {
                period: {{ this.period|tojson }},
            }
        );
        var {{this.get_name()}}_control = new L.Control.TimeDimensionCustom(
            {{ this.options|tojavascript }}
        );
        {{this._parent.get_name()}}.addControl({{this.get_name()}}_control);

        var geoJsonLayer = L.geoJson({{this.data}}, {
                pointToLayer: function (feature, latLng) {
                    if (feature.properties.icon == 'marker') {
                        if(feature.properties.iconstyle){
                            return new L.Marker(latLng, {
                                icon: L.icon(feature.properties.iconstyle)});
                        }
                        //else
                        return new L.Marker(latLng);
                    }
                    if (feature.properties.icon == 'circle') {
                        if (feature.properties.iconstyle) {
                            return new L.circleMarker(latLng, feature.properties.iconstyle)
                            };
                        //else
                        return new L.circleMarker(latLng);
                    }
                    //else

                    return new L.Marker(latLng);
                },
                style: function (feature) {
                    return feature.properties.style;
                },
                onEachFeature: function(feature, layer) {
                    if (feature.properties.popup) {
                    layer.bindPopup(feature.properties.popup);
                    }
                    if (feature.properties.tooltip) {
                        layer.bindTooltip(feature.properties.tooltip);
                    }
                }
            })

        var {{this.get_name()}} = L.timeDimension.layer.geoJson(
            geoJsonLayer,
            {
                updateTimeDimension: true,
                addlastPoint: {{ this.add_last_point|tojson }},
                duration: {{ this.duration }},
            }
        );
        // Without a duration Leaflet.TimeDimension starts at time 0, which
        // hides features whose times are all before 1970.
        {{this.get_name()}}._getFeatureBetweenDates = function(feature, minTime, maxTime) {
            if (!this._duration) {
                minTime = -Infinity;
            }
            var visible = L.TimeDimension.Layer.GeoJson.prototype._getFeatureBetweenDates.call(
                this, feature, minTime, maxTime
            );
            // Leaflet.TimeDimension 1.1.1 returns the entire route when its
            // last timestamp is at the start of the time window.
            if (visible && this._duration && visible.geometry.type === "LineString") {
                var times = this._getFeatureTimes(feature);
                if (times[times.length - 1] === minTime) {
                    visible.geometry.coordinates = feature.geometry.coordinates.slice(times.indexOf(minTime));
                }
            }
            return visible;
        };
        {{this.get_name()}}.addTo({{this._parent.get_name()}});
    """)  # noqa
    expected = normalize(tmpl.render(this=tgj))
    assert expected in out

    bounds = m.get_bounds()
    assert bounds == [[-53.0, -158.0], [50.0, 158.0]], bounds


def test_timestamped_geo_json_escapes_script_tags():
    payload = "</script><script>alert(1)</script>"
    data = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [0, 0]},
                "properties": {"times": ["2017-06-02"], "name": payload},
            }
        ],
    }
    m = folium.Map()
    tgj = plugins.TimestampedGeoJson(data).add_to(m)
    out = m._parent.render()

    assert payload not in out
    assert json.loads(tgj.data) == data


@pytest.mark.parametrize("convert", [json.dumps, OrderedDict, lambda data: [data]])
def test_timestamped_geo_json_other_types_escape_script_tags(convert):
    payload = "<!-- </script><script>alert(1)</script>"
    data = {
        "type": "Feature",
        "geometry": {"type": "Point", "coordinates": [0, 0]},
        "properties": {"times": ["2017-06-02"], "name": payload},
    }
    m = folium.Map()
    plugins.TimestampedGeoJson(convert(data)).add_to(m)
    out = m.get_root().render()

    assert "</script><script>alert" not in out
    assert "<!--" not in out


def test_timestamped_geo_json_javascript_expression():
    m = folium.Map()
    plugins.TimestampedGeoJson("get_data('a < b')").add_to(m)

    assert "L.geoJson(get_data('a < b'), {" in m.get_root().render()


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig"])
def test_timestamped_geo_json_from_file_escapes_script_tags(tmp_path, encoding):
    payload = "</script><script>alert(1)</script>"
    data = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [0, 0]},
                "properties": {"times": ["2017-06-02"], "name": payload},
            }
        ],
    }
    path = tmp_path / "data.geojson"
    path.write_text(json.dumps(data), encoding=encoding)
    m = folium.Map()
    with open(path, encoding=encoding) as f:
        tgj = plugins.TimestampedGeoJson(f).add_to(m)
    out = m._parent.render()

    assert payload not in out
    assert json.loads(tgj.data) == data


def test_timestamped_geo_json_from_dict_subclass():
    text = """{
        "type": "Feature",
        "geometry": {"type": "Point", "coordinates": [4, 50]},
        "properties": {"times": ["2017-06-02"], "popup": null}
    }"""
    data = json.loads(text, object_pairs_hook=OrderedDict)
    layer = plugins.TimestampedGeoJson(data)

    assert json.loads(layer.data) == json.loads(text)
    assert layer.get_bounds() == [[50, 4], [50, 4]]


def test_timestamped_geo_json_date_options_with_quotes():
    m = folium.Map()
    data = {"type": "FeatureCollection", "features": []}
    plugins.TimestampedGeoJson(data, date_options='YYYY "Q"Q').add_to(m)
    out = m.get_root().render()
    assert 'newdate.format("YYYY \\"Q\\"Q");' in out


def test_timestamped_geo_json_with_timestamps():
    pd = pytest.importorskip("pandas")
    data = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [0, 0]},
                "properties": {"times": [pd.Timestamp("2020-01-02")]},
            }
        ],
    }
    layer = plugins.TimestampedGeoJson(data)
    assert json.loads(layer.data)["features"][0]["properties"]["times"] == [
        "2020-01-02T00:00:00"
    ]


@pytest.mark.skipif(shutil.which("node") is None, reason="requires Node.js")
def test_timestamped_geo_json_finished_route():
    data = {"type": "FeatureCollection", "features": []}
    layer = plugins.TimestampedGeoJson(data, duration="PT1S")
    layer.add_to(folium.Map())
    name = layer.get_name()
    script = layer._template.module.script(layer)
    start = script.index(f"{name}._getFeatureBetweenDates =")
    override = script[start : script.index(f"{name}.addTo(")]
    # Simulate the plugin returning the entire feature at the time boundary.
    setup = f"""
        const assert = require("assert");
        const prototype = {{
            _getFeatureBetweenDates: feature => JSON.parse(JSON.stringify(feature))
        }};
        const L = {{TimeDimension: {{Layer: {{GeoJson: {{prototype}}}}}}}};
        const {name} = {{
            _duration: {layer.duration},
            _getFeatureTimes: feature => feature.properties.times,
        }};
    """
    check = f"""
        const coordinates = [[0, 0], [1, 1], [2, 2]];
        function visible(type, times) {{
            const feature = {{geometry: {{type, coordinates}}, properties: {{times}}}};
            return {name}._getFeatureBetweenDates(feature, 20, 1020).geometry.coordinates;
        }}
        assert.deepStrictEqual(visible("LineString", [0, 10, 20]), [[2, 2]]);
        assert.deepStrictEqual(visible("LineString", [0, 19.5, 20]), [[2, 2]]);
        assert.deepStrictEqual(visible("LineString", [0, 20, 20]), [[1, 1], [2, 2]]);
        assert.deepStrictEqual(visible("LineString", [25, 30, 40]), coordinates);
        assert.deepStrictEqual(visible("MultiPoint", [0, 10, 20]), coordinates);
    """
    subprocess.run(["node"], input=setup + override + check, text=True, check=True)


def test_timestamped_geo_json_escapes_duration():
    data = {"type": "FeatureCollection", "features": []}
    layer = plugins.TimestampedGeoJson(data, duration='P1D"</script>')
    m = folium.Map()
    layer.add_to(m)

    out = m.get_root().render()

    assert 'duration: "P1D\\"\\u003c/script\\u003e",' in out


@pytest.mark.skipif(shutil.which("node") is None, reason="requires Node.js")
@pytest.mark.parametrize(
    "timezone, daily, hourly",
    [
        ("America/New_York", "2017-06-02 00", "2017-06-01 20"),
        ("UTC", "2017-06-02 00", "2017-06-02 00"),
        ("Asia/Karachi", "2017-06-02 00", "2017-06-02 05"),
    ],
)
def test_timestamped_dates_in_the_timezone_of_the_reader(timezone, daily, hourly):
    layer = plugins.TimestampedGeoJson({"type": "FeatureCollection", "features": []})
    layer.add_to(folium.Map())
    script = layer._template.module.script(layer)
    control = script[script.index("L.Control.TimeDimensionCustom =") :]
    control = control[: control.index("});") + 3]
    setup = """
        const assert = require("assert");
        const L = {Control: {TimeDimension: {extend: obj => obj}}};
        function moment(ms) {
            return moment.utc(+ms - new Date(ms).getTimezoneOffset() * 60000);
        }
        moment.utc = ms => ({
            format: () => new Date(ms).toISOString().slice(0, 13).replace("T", " ")
        });
    """
    check = f"""
        const start = Date.parse("2017-06-02");
        const display = L.Control.TimeDimensionCustom;
        display._timeDimension = {{getAvailableTimes: () => [start, start + 86400000]}};
        assert.strictEqual(display._getDisplayDateFormat(new Date(start)), "{daily}");
        display._timeDimension = {{getAvailableTimes: () => [start, start + 3600000]}};
        assert.strictEqual(display._getDisplayDateFormat(new Date(start)), "{hourly}");
    """
    env = {**os.environ, "TZ": timezone}
    subprocess.run(
        ["node"], input=setup + control + check, text=True, check=True, env=env
    )
