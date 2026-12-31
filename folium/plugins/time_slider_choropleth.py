from typing import Any

from folium.elements import JSCSSMixin
from folium.features import GeoJson
from folium.folium import Map
from folium.map import Layer
from folium.template import Template
from folium.utilities import get_bounds, get_obj_in_upper_tree


class TimeSliderChoropleth(JSCSSMixin, Layer):
    """
    Create a choropleth with a timeslider for timestamped data.

    Visualize timestamped data, allowing users to view the choropleth at
    different timestamps using a slider.

    Parameters
    ----------
    data: str or dict
        geojson string or dict
    styledict: dict
        A dictionary where the keys are the geojson feature ids and the values are
        dicts of `{time: style_options_dict}`, with the time in seconds since the
        epoch.
    date_options: str, default "ddd MMM DD YYYY"
        A format string to render the currently active time in the control.
        Dates without a time (all at midnight UTC) are the same for every reader,
        other times are shown in the time zone of the reader.
    highlight: bool, default False
        Whether to show a visual effect on mouse hover and click.
    name : string, default None
        The name of the Layer, as it will appear in LayerControls.
    overlay : bool, default True
        Adds the layer as an optional overlay (True) or the base layer (False).
    control : bool, default True
        Whether the Layer will be included in LayerControls.
    show: bool, default True
        Whether the layer will be shown on opening.
    init_timestamp: int, default 0
        Initial time-stamp index on the slider. Must be in the range
        `[-L, L-1]`, where `L` is the maximum number of time stamps in
        `styledict`. For example, use `-1` to initialize the slider to the
        latest timestamp.
    stroke_dash_array: str or None, default "5,5"
        Dash pattern of the feature borders, as an SVG `stroke-dasharray` value.
        Use None for solid borders.
    """

    _template = Template("""
        {% macro script(this, kwargs) %}
        {
            {# strings, to match the keys of styledict: 1.0 would become 1 as a number #}
            let timestamps = {{ this.timestamps|map("string")|list|tojson }};
            let styledict = {{ this.styledict|tojson }};
            let current_timestamp = timestamps[{{ this.init_timestamp }}];

            function selectFeature(id) {
                return d3.selectAll('#{{ this.get_name() }}-feature-' + CSS.escape(id));
            }

            // dates without a time are the same day in every time zone
            let whole_days = timestamps.every(timestamp => timestamp % 86400 === 0);

            function formatDate(date) {
               var newdate = whole_days ? moment.utc(date) : new moment(date);
               return newdate.format({{this.date_format|tojson}});
            }

            let slider_body = d3.select("body").insert("div", "div.folium-map")
                .attr("id", "slider_{{ this.get_name() }}")
                // overlay the slider on the map so it doesn't push the map
                // (and its attribution) out of view
                .style("position", "absolute")
                .style("top", "10px")
                .style("left", "50%")
                .style("transform", "translateX(-50%)")
                .style("z-index", "999")
                .style("background", "rgba(255, 255, 255, 0.8)")
                .style("border-radius", "4px")
                .style("padding", "2px 8px");
            $("#slider_{{ this.get_name() }}").hide();
            // insert time slider label
            slider_body.append("output")
                .attr("width", "100")
                .style('font-size', '18px')
                .style('text-align', 'center')
                .style('font-weight', '500%')
                .style('margin', '5px');
            // insert time slider
            slider_body.append("input")
                .attr("type", "range")
                .attr("width", "100px")
                .attr("min", 0)
                .attr("max", timestamps.length - 1)
                .attr("value", {{ this.init_timestamp }})
                .attr("step", "1")
                .style('align', 'center');

            let datestring = formatDate(current_timestamp * 1000);
            d3.select("#slider_{{ this.get_name() }} > output").text(datestring);

            let fill_map = function(){
                for (var feature_id in styledict){
                    const active = current_timestamp in styledict[feature_id];
                    let style = styledict[feature_id][current_timestamp] || {
                        color: 'white', opacity: 0
                    };
                    selectFeature(feature_id)
                        .attr('fill', style.color)
                        .attr('stroke-opacity', active ? {{ this.stroke_opacity }} : 0)
                        .style('pointer-events', active ? null : 'none')
                        .style('fill-opacity', style.opacity);
                }
            }

            d3.select("#slider_{{ this.get_name() }} > input").on("input", function() {
                current_timestamp = timestamps[this.value];
                let datestring = formatDate(current_timestamp * 1000);
                d3.select("#slider_{{ this.get_name() }} > output").text(datestring);
                fill_map();
            });

            let onEachFeature;
            {% if this.highlight %}
                 onEachFeature = function(feature, layer) {
                    const styles = styledict[feature.id];
                    layer.on({
                        mouseout: function(e) {
                        if (styles && styles[current_timestamp]) {
                            var opacity = styles[current_timestamp].opacity;
                            selectFeature(e.target.feature.id).style('fill-opacity', opacity);
                        }
                    },
                        mouseover: function(e) {
                        if (styles && styles[current_timestamp]) {
                            selectFeature(e.target.feature.id).style('fill-opacity', 1);
                        }
                    },
                        click: function(e) {
                            if (e.target.getBounds) {
                                e.target._map.fitBounds(e.target.getBounds());
                            }
                    }
                    });
                };
            {% endif %}

            var {{ this.get_name() }} = L.geoJson(
                {{ this.data|tojson }},
                {
                    {% if this.prefer_canvas %}
                    // The styles are set on SVG elements.
                    renderer: L.svg(),
                    {% endif %}
                    onEachFeature: onEachFeature
                }
            );

            {{ this.get_name() }}.setStyle(function(feature) {
                return (feature.properties || {}).style;
            });

            let onOverlayAdd = function(e) {
                let setPathId = function(layer, id) {
                    if (layer instanceof L.LayerGroup) {
                        // a GeometryCollection has a layer for each geometry
                        layer.eachLayer((child) => setPathId(child, id));
                    } else if (layer instanceof L.Path) {
                        // a point is drawn as a marker, which has no path
                        layer._path.id = id;
                    }
                }
                {{ this.get_name() }}.eachLayer(function (layer) {
                    setPathId(layer, '{{ this.get_name() }}-feature-' + layer.feature.id);
                });

                $("#slider_{{ this.get_name() }}").show();

                d3.selectAll('path[id^="{{ this.get_name() }}-feature-"]')
                .attr('stroke', '{{ this.stroke_color }}')
                .attr('stroke-width', {{ this.stroke_width }})
                .attr('stroke-dasharray', {{ this.stroke_dash_array|tojson }})
                .attr('stroke-opacity', {{ this.stroke_opacity }})
                .attr('fill-opacity', 0);

                fill_map();
            }
            {{ this.get_name() }}.on('add', onOverlayAdd);
            {{ this.get_name() }}.on('remove', function() {
                $("#slider_{{ this.get_name() }}").hide();
            })

            {%- if this.show %}
            {{ this.get_name() }}.addTo({{ this._parent.get_name() }});
            $("#slider_{{ this.get_name() }}").show();
            {%- endif %}
        }
        {% endmacro %}
        """)

    default_js = [
        ("d3v4", "https://d3js.org/d3.v4.min.js"),
        (
            "moment",
            "https://cdnjs.cloudflare.com/ajax/libs/moment.js/2.18.1/moment.min.js",
        ),
    ]

    data: dict[str, Any]
    date_format: str
    highlight: bool

    stroke_opacity: float
    stroke_width: float
    stroke_color: str
    stroke_dash_array: str | None

    timestamps: list[Any]
    styledict: dict[str, dict[Any, Any]]
    init_timestamp: int
    prefer_canvas: bool

    def __init__(
        self,
        data: str | dict[str, Any],
        styledict: dict[str, dict[Any, Any]],
        date_options: str = "ddd MMM DD YYYY",
        highlight: bool = False,
        name: str | None = None,
        overlay: bool = True,
        control: bool = True,
        show: bool = True,
        init_timestamp: int = 0,
        stroke_opacity: float = 1,
        stroke_width: float = 0.8,
        stroke_color: str = "#FFFFFF",
        stroke_dash_array: str | None = "5,5",
    ):
        super().__init__(name=name, overlay=overlay, control=control, show=show)
        self.data = GeoJson.process_data(GeoJson({}), data)
        self.date_format = date_options
        self.highlight = highlight

        self.stroke_opacity = stroke_opacity
        self.stroke_width = stroke_width
        self.stroke_color = stroke_color
        self.stroke_dash_array = stroke_dash_array

        if not isinstance(styledict, dict):
            raise ValueError(f"styledict must be a dictionary, got {styledict!r}")

        for val in styledict.values():
            if not isinstance(val, dict):
                raise ValueError(
                    f"Each item in styledict must be a dictionary, got {val!r}"
                )

        # Match the string keys in the serialized style dictionary before deduplication.
        by_key = {
            str(timestamp): timestamp
            for feature in styledict.values()
            for timestamp in feature
        }
        try:
            timestamps = sorted(by_key.values(), key=float)
        except (TypeError, ValueError):
            timestamps = sorted(by_key.values(), key=str)

        self.timestamps = timestamps
        self.styledict = styledict
        assert (
            -len(timestamps) <= init_timestamp < len(timestamps)
        ), f"init_timestamp must be in the range [-{len(timestamps)}, {len(timestamps)}) but got {init_timestamp}"
        if init_timestamp < 0:
            init_timestamp = len(timestamps) + init_timestamp
        self.init_timestamp = init_timestamp
        self.prefer_canvas = False

    def render(self, **kwargs: Any) -> None:  # type: ignore[override]
        parent_map = get_obj_in_upper_tree(self, Map)
        assert isinstance(parent_map, Map)
        self.prefer_canvas = bool(parent_map.options.get("prefer_canvas"))
        super().render(**kwargs)

    def _get_self_bounds(self) -> list[list[float | None]]:
        """
        Computes the bounds of the object itself (not including its children)
        in the form [[lat_min, lon_min], [lat_max, lon_max]].

        """
        return get_bounds(self.data, lonlat=True)
