"""
Test TimestampedGeoJson
-----------------------

"""

import json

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
            _getDisplayDateFormat: function(date){
                var newdate = new moment(date);
                console.log(newdate)
                return newdate.format({{ this.date_options|tojson }});
            }
        });
        {{this._parent.get_name()}}.timeDimension = L.timeDimension(
            {
                period: {{ this.period|tojson }},
            }
        );
        var timeDimensionControl = new L.Control.TimeDimensionCustom(
            {{ this.options|tojavascript }}
        );
        {{this._parent.get_name()}}.addControl(this.timeDimensionControl);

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
            return L.TimeDimension.Layer.GeoJson.prototype._getFeatureBetweenDates.call(
                this, feature, minTime, maxTime
            );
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
