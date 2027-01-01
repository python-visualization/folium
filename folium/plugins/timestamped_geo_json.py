import json
from typing import IO, Any, cast

from branca.element import MacroElement

from folium.elements import JSCSSMixin
from folium.folium import Map
from folium.plugins.polyline_text_path import PolyLineTextPath
from folium.template import Template, _to_escaped_json
from folium.utilities import TypePosition, get_bounds, remove_empty


class TimestampedGeoJson(JSCSSMixin, MacroElement):
    """
    Creates a TimestampedGeoJson plugin from timestamped GeoJSONs to append
    into a map with Map.add_child.

    A geo-json is timestamped if:

    * it contains only features of types LineString, MultiPoint, MultiLineString,
      Polygon and MultiPolygon.
    * each feature has a 'times' property with the same length as the
      coordinates array.
    * each element of each 'times' property is a timestamp in ms since epoch,
      or in ISO string.

    Eventually, you may have Point features with a 'times' property being an
    array of length 1.

    Parameters
    ----------
    data: file, dict or str.
        The timestamped geo-json data you want to plot.

        * If file, then data will be read in the file and fully embedded in
          Leaflet's javascript.
        * If dict, then data will be converted to json and embedded in the
          javascript.
        * If str, then data will be passed to the javascript as-is.
    transition_time: int, default 200.
        The duration in ms of a transition from between timestamps.
    loop: bool, default True
        Whether the animation shall loop.
    auto_play: bool, default True
        Whether the animation shall start automatically at startup.
    add_last_point: bool, default True
        Whether a point is added at the last valid coordinate of a LineString.
    period: str, default "P1D"
        Used to construct the array of available times starting
        from the first available time. Format: ISO8601 Duration
        ex: 'P1M' 1/month, 'P1D' 1/day, 'PT1H' 1/hour, and 'PT1M' 1/minute
    duration: str, default None
        Period of time which the features will be shown on the map after their
        time has passed. If None, all previous times will be shown.
        Format: ISO8601 Duration
        ex: 'P1M' 1/month, 'P1D' 1/day, 'PT1H' 1/hour, and 'PT1M' 1/minute
    date_display_format: str, default None
        Show the current time in a separate map control using a Moment.js
        format, such as ``"YYYY"``. None disables the extra control.
    date_display_position: str, default "topright"
        Leaflet position of the extra date control.
    line_text: str, default None
        Text drawn along animated LineStrings, for example " ▶ ".
        This loads Leaflet.TextPath and requires SVG rendering.
    line_text_options: dict, default None
        Leaflet.TextPath options. Text repeats by default. See
        :class:`~folium.plugins.PolyLineTextPath` for supported options.

    Examples
    --------
    >>> TimestampedGeoJson(
    ...     {
    ...         "type": "FeatureCollection",
    ...         "features": [
    ...             {
    ...                 "type": "Feature",
    ...                 "geometry": {
    ...                     "type": "LineString",
    ...                     "coordinates": [[-70, -25], [-70, 35], [70, 35]],
    ...                 },
    ...                 "properties": {
    ...                     "times": [1435708800000, 1435795200000, 1435881600000],
    ...                     "tooltip": "my tooltip text",
    ...                 },
    ...             }
    ...         ],
    ...     }
    ... )

    See https://github.com/socib/Leaflet.TimeDimension for more information.

    """

    _template = Template("""
        {% macro script(this, kwargs) %}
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

            var geoJsonLayer = L.geoJson({{ this.data|escape_script_tags }}, {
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
                        {% if this.line_text is not none %}
                        if (feature.geometry.type === 'LineString' &&
                            feature.geometry.coordinates.length >= 2) {
                            layer.setText({{ this.line_text|tojson }},
                                          {{ this.line_text_options|tojavascript }});
                        }
                        {% endif %}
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
            {% if this.date_display_format is not none %}
            var {{this.get_name()}}_dimension = {{this._parent.get_name()}}.timeDimension;
            var {{this.get_name()}}_dateControl = L.control({
                position: {{ this.date_display_position|tojson }}
            });
            {{this.get_name()}}_dateControl.onAdd = function() {
                var element = L.DomUtil.create('div', 'leaflet-control');
                element.style.background = 'white';
                element.style.padding = '0.4em 0.7em';
                element.style.fontWeight = 'bold';
                var update = function() {
                    var time = {{this.get_name()}}_dimension.getCurrentTime();
                    element.textContent = time == null ? '' : {{this.get_name()}}_control._getDisplayMoment(time).format(
                        {{ this.date_display_format|tojson }}
                    );
                };
                this._updateDateDisplay = update;
                {{this.get_name()}}_dimension.on('timeload', update);
                update();
                return element;
            };
            {{this.get_name()}}_dateControl.onRemove = function() {
                {{this.get_name()}}_dimension.off('timeload', this._updateDateDisplay);
            };
            {{this.get_name()}}_dateControl.addTo({{this._parent.get_name()}});
            {% endif %}
        {% endmacro %}
        """)  # noqa

    default_js = [
        (
            "jquery3.7.1",
            "https://cdnjs.cloudflare.com/ajax/libs/jquery/3.7.1/jquery.min.js",
        ),
        (
            "jqueryui1.10.2",
            "https://cdnjs.cloudflare.com/ajax/libs/jqueryui/1.10.2/jquery-ui.min.js",
        ),
        (
            "iso8601",
            "https://cdn.jsdelivr.net/npm/iso8601-js-period@0.2.1/iso8601.min.js",
        ),
        (
            "leaflet.timedimension",
            "https://cdn.jsdelivr.net/npm/leaflet-timedimension@1.1.1/dist/leaflet.timedimension.min.js",
        ),
        # noqa
        (
            "moment",
            "https://cdnjs.cloudflare.com/ajax/libs/moment.js/2.18.1/moment.min.js",
        ),
    ]
    default_css = [
        (
            "highlight.js_css",
            "https://cdnjs.cloudflare.com/ajax/libs/highlight.js/8.4/styles/default.min.css",
        ),
        (
            "leaflet.timedimension_css",
            "https://cdn.jsdelivr.net/npm/leaflet-timedimension@1.1.1/dist/leaflet.timedimension.control.css",
        ),
    ]

    embed: bool
    data: str
    add_last_point: bool
    period: str
    date_options: str
    date_display_format: str | None
    date_display_position: TypePosition
    duration: str
    line_text: str | None
    line_text_options: dict[str, Any]
    options: dict[str, Any]

    def __init__(
        self,
        data: IO[Any] | str | dict[str, Any],
        transition_time: int = 200,
        loop: bool = True,
        auto_play: bool = True,
        add_last_point: bool = True,
        period: str = "P1D",
        min_speed: float = 0.1,
        max_speed: float = 10,
        loop_button: bool = False,
        date_options: str = "YYYY-MM-DD HH:mm:ss",
        time_slider_drag_update: bool = False,
        duration: str | None = None,
        speed_slider: bool = True,
        date_display_format: str | None = None,
        date_display_position: TypePosition = "topright",
        line_text: str | None = None,
        line_text_options: dict[str, Any] | None = None,
    ):
        super().__init__()
        self._name = "TimestampedGeoJson"

        if "read" in dir(data):
            self.embed = True
            content = cast(IO[Any], data).read()
            if isinstance(content, str):
                content = content.lstrip("﻿")
            self.data = _to_escaped_json(json.loads(content))
        elif isinstance(data, dict):
            self.embed = True
            self.data = _to_escaped_json(data)
        else:
            self.embed = False
            self.data = cast(str, data)
        self.add_last_point = bool(add_last_point)
        self.period = period
        self.date_options = date_options
        if date_display_position not in (
            "topleft",
            "topright",
            "bottomleft",
            "bottomright",
        ):
            raise ValueError("Invalid date display position")
        if date_display_format is not None and not isinstance(date_display_format, str):
            raise TypeError("date_display_format must be a string or None")
        self.date_display_format = date_display_format
        self.date_display_position = date_display_position
        self.duration = "undefined" if duration is None else _to_escaped_json(duration)
        if line_text is not None and (not isinstance(line_text, str) or not line_text):
            raise ValueError("line_text must be a nonempty string or None")
        self.line_text = line_text
        self.line_text_options = {"repeat": True, **(line_text_options or {})}
        self.default_js = list(self.default_js)
        if line_text is not None:
            self.default_js.extend(PolyLineTextPath.default_js)

        self.options = remove_empty(
            position="bottomleft",
            min_speed=min_speed,
            max_speed=max_speed,
            auto_play=auto_play,
            loop_button=loop_button,
            time_slider_drag_update=time_slider_drag_update,
            speed_slider=speed_slider,
            player_options={
                "transitionTime": int(transition_time),
                "loop": loop,
                "startOver": True,
            },
        )

    def render(self, **kwargs: Any) -> None:  # type: ignore[override]
        assert isinstance(
            self._parent, Map
        ), "TimestampedGeoJson can only be added to a Map object."
        super().render(**kwargs)

    def _get_self_bounds(self) -> list[list[float | None]]:
        """
        Computes the bounds of the object itself (not including it's children)
        in the form [[lat_min, lon_min], [lat_max, lon_max]].

        """
        if not self.embed:
            raise ValueError("Cannot compute bounds of non-embedded GeoJSON.")

        data = json.loads(self.data)
        if "features" not in data.keys():
            # Catch case when GeoJSON is just a single Feature or a geometry.
            if not (isinstance(data, dict) and "geometry" in data.keys()):
                # Catch case when GeoJSON is just a geometry.
                data = {"type": "Feature", "geometry": data}
            data = {"type": "FeatureCollection", "features": [data]}

        return get_bounds(data, lonlat=True)
