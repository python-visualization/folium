from collections.abc import Iterable
from typing import Any, Literal, TypeAlias, TypeVar

from branca.element import Element

from folium.elements import JSCSSMixin
from folium.folium import Map
from folium.map import Layer
from folium.plugins.heat_map import _validate_weight
from folium.template import Template
from folium.utilities import (
    TypePosition,
    get_obj_in_upper_tree,
    if_pandas_df_convert_to_numpy,
    none_max,
    none_min,
    validate_location,
)

_GradientKeyT = TypeVar("_GradientKeyT", bound=float | str)
_BoolStr: TypeAlias = Literal["true", "false"]


class HeatMapWithTime(JSCSSMixin, Layer):
    """
    Create a HeatMapWithTime layer

    Parameters
    ----------
    data: list of list of points of the form [lat, lng] or [lat, lng, weight]
        The points you want to plot. The outer list corresponds to the various time
        steps in sequential order. (weight is in (0, 1] range and defaults to 1 if
        not specified for a point)
    index: Index giving the label (or timestamp) of the elements of data. Should have
        the same length as data, or is replaced by a simple count if not specified.
    name : string, default None
        The name of the Layer, as it will appear in LayerControls.
    radius: default 15.
        The radius used around points for the heatmap.
    blur: default 0.8.
        Blur strength used for the heatmap. Must be between 0 and 1.
    min_opacity: default 0
        The minimum opacity for the heatmap.
    max_opacity: default 0.6
        The maximum opacity for the heatmap.
    scale_radius: default False
        Scale the radius of the points based on the zoom level.
    gradient: dict, default None
        Match point density values to colors. Color can be a name ('red'),
        RGB values ('rgb(255,0,0)') or a hex number ('#FF0000').
    use_local_extrema: default False
        Defines whether the heatmap uses a global extrema set found from the input data
        OR a local extrema (the maximum and minimum of the currently displayed view).
    auto_play: default False
        Automatically play the animation across time.
    display_index: default True
        Display the index (usually time) in the time control.
    index_steps: default 1
        Steps to take in the index dimension between animation steps.
    start_index: int, default 0
        Position (0-based) in `data` of the time step shown when the map opens.
        Negative values count from the end, so -1 starts at the last time step.
    min_speed: default 0.1
        Minimum fps speed for animation.
    max_speed: default 10
        Maximum fps speed for animation.
    speed_step: default 0.1
        Step between different fps speeds on the speed slider.
    position: default 'bottomleft'
        Position string for the time slider. Format: 'bottom/top'+'left/right'.
    overlay : bool, default True
        Adds the layer as an optional overlay (True) or the base layer (False).
    control : bool, default True
        Whether the Layer will be included in LayerControls.
    show: bool, default True
        Whether the layer will be shown on opening.
    pane: str, default "overlayPane"
        Name of the map pane the heatmap is drawn in. Use a
        :class:`folium.map.CustomPane` with a higher ``z_index`` to draw the
        heatmap on top of image overlays, which otherwise cover it.

    """

    _template = Template("""
        {% macro header(this, kwargs) %}
            <script>
            var PanedHeatmapOverlay = HeatmapOverlay.extend({
                initialize: function(config, pane) {
                    HeatmapOverlay.prototype.initialize.call(this, config);
                    this._paneName = pane || 'overlayPane';
                },
                onAdd: function(map) {
                    HeatmapOverlay.prototype.onAdd.call(this, map);
                    map.getPane(this._paneName).appendChild(this._el);
                },
                onRemove: function(map) {
                    L.DomUtil.remove(this._el);
                    map.off('moveend', this._reset, this);
                }
            });

            var TDHeatmap = L.TimeDimension.Layer.extend({
                initialize: function(data, options) {
                    var heatmapCfg = {
                        radius: 15,
                        blur: 0.8,
                        maxOpacity: 1.,
                        scaleRadius: false,
                        useLocalExtrema: false,
                        latField: 'lat',
                        lngField: 'lng',
                        valueField: 'count',
                        defaultWeight : 1,
                    };
                    heatmapCfg = $.extend({}, heatmapCfg, options.heatmapOptions || {});
                    var layer = new PanedHeatmapOverlay(heatmapCfg, options.pane);
                    L.TimeDimension.Layer.prototype.initialize.call(this, layer, options);
                    this._currentLoadedTime = 0;
                    this._currentTimeData = {
                        data: []
                        };
                    this.data= data;
                    this.defaultWeight = heatmapCfg.defaultWeight || 1;
                },
                onAdd: function(map) {
                    L.TimeDimension.Layer.prototype.onAdd.call(this, map);
                    map.addLayer(this._baseLayer);
                    if (this._timeDimension) {
                        this._getDataForTime(this._timeDimension.getCurrentTime());
                    }
                },
                _onNewTimeLoading: function(ev) {
                    this._getDataForTime(ev.time);
                    return;
                },
                isReady: function(time) {
                    return (this._currentLoadedTime == time);
                },
                _update: function() {
                    this._baseLayer.setData(this._currentTimeData);
                    return true;
                },
                _getDataForTime: function(time) {
                    delete this._currentTimeData.data;
                    this._currentTimeData.data = [];
                    var data = this.data[time-1];
                    for (var i = 0; i < data.length; i++) {
                        this._currentTimeData.data.push({
                                lat: data[i][0],
                                lng: data[i][1],
                                count: data[i].length>2 ? data[i][2] : this.defaultWeight
                            });
                        }
                    this._currentLoadedTime = time;
                    if (this._timeDimension && time == this._timeDimension.getCurrentTime() && !this._timeDimension.isLoading()) {
                        this._update();
                    }
                    this.fire('timeload', {
                        time: time
                    });
                }
            });

            L.Control.TimeDimensionCustom = L.Control.TimeDimension.extend({
                initialize: function(index, options) {
                    var playerOptions = {
                        buffer: 1,
                        minBufferReady: -1
                        };
                    options.playerOptions = $.extend({}, playerOptions, options.playerOptions || {});
                    L.Control.TimeDimension.prototype.initialize.call(this, options);
                    this.index = index;
                },
                _getDisplayDateFormat: function(date) {
                    return this.index[date.getTime()-1];
                }
            });
            </script>
        {% endmacro %}

        {% macro script(this, kwargs) %}

            var times = {{this.times}};

            var {{this.get_name()}}_timeDimension = L.timeDimension(
                {times : times, currentTime: new Date({{this.start_index + 1}})}
            );
            {{this.parent_map.get_name()}}.timeDimension = {{this.get_name()}}_timeDimension;

            var {{this._control_name}} = new L.Control.TimeDimensionCustom({{ this.index|tojson }}, {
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
                .addTo({{this.parent_map.get_name()}});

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
                        {% if this.gradient %}gradient: {{ this.gradient|tojavascript }}{% endif %}
                    }
                });

        {% endmacro %}
        """)

    default_js = [
        (
            "iso8601",
            "https://cdn.jsdelivr.net/npm/iso8601-js-period@0.2.1/iso8601.min.js",
        ),
        (
            "leaflet.timedimension.min.js",
            "https://cdn.jsdelivr.net/npm/leaflet-timedimension@1.1.1/dist/leaflet.timedimension.min.js",
        ),
        (
            "heatmap.min.js",
            "https://cdn.jsdelivr.net/gh/python-visualization/folium/folium/templates/pa7_hm.min.js",
        ),
        (
            "leaflet-heatmap.js",
            "https://cdn.jsdelivr.net/gh/python-visualization/folium/folium/templates/pa7_leaflet_hm.min.js",
        ),
    ]
    default_css = [
        (
            "leaflet.timedimension.control.min.css",
            "https://cdn.jsdelivr.net/npm/leaflet-timedimension@1.1.1/dist/leaflet.timedimension.control.css",
        )
    ]

    parent_map: Element

    data: list[list[list[float]]]
    index: list[str]
    times: list[int]

    radius: float
    blur: float
    min_opacity: float
    max_opacity: float
    scale_radius: _BoolStr
    use_local_extrema: _BoolStr
    gradient: dict[Any, str] | None
    pane: str

    auto_play: _BoolStr
    display_index: _BoolStr
    min_speed: float
    max_speed: float
    position: TypePosition
    speed_step: float
    index_steps: int
    start_index: int

    backward_button: _BoolStr
    forward_button: _BoolStr
    limit_sliders: _BoolStr
    limit_minimum_range: int
    loop_button: _BoolStr
    speed_slider: _BoolStr
    time_slider: _BoolStr
    play_button: _BoolStr
    play_reverse_button: _BoolStr
    time_slider_drag_update: _BoolStr
    style_NS: str

    def __init__(
        self,
        data: Any,
        index: Iterable[Any] | None = None,
        name: str | None = None,
        radius: float = 15,
        blur: float = 0.8,
        min_opacity: float = 0,
        max_opacity: float = 0.6,
        scale_radius: bool = False,
        gradient: dict[_GradientKeyT, str] | None = None,
        use_local_extrema: bool = False,
        auto_play: bool = False,
        display_index: bool = True,
        index_steps: int = 1,
        start_index: int = 0,
        min_speed: float = 0.1,
        max_speed: float = 10,
        speed_step: float = 0.1,
        position: TypePosition = "bottomleft",
        overlay: bool = True,
        control: bool = True,
        show: bool = True,
        pane: str = "overlayPane",
    ):
        super().__init__(name=name, overlay=overlay, control=control, show=show)
        self._name = "HeatMap"
        self._control_name = self.get_name() + "Control"

        # Input data.
        # Plain floats and strings, so that numpy and pandas input renders as JSON.
        self.data = [
            [
                validate_location(point[:2]) + [_validate_weight(w) for w in point[2:]]
                for point in map(list, if_pandas_df_convert_to_numpy(frame))
            ]
            for frame in data
        ]
        n_frames = len(self.data)
        self.index = (
            [str(label) for label in index]
            if index is not None
            else [str(i) for i in range(1, n_frames + 1)]
        )
        if n_frames != len(self.index):
            raise ValueError(
                "Input data and index are not of compatible lengths."
            )  # noqa
        self.times = list(range(1, n_frames + 1))
        if n_frames and not -n_frames <= start_index < n_frames:
            raise ValueError(
                f"start_index must be between {-n_frames} and {n_frames - 1}, "
                f"got {start_index}."
            )
        self.start_index = start_index % n_frames if n_frames else 0

        # Heatmap settings.
        self.radius = radius
        self.blur = blur
        self.min_opacity = min_opacity
        self.max_opacity = max_opacity
        self.scale_radius = "true" if scale_radius else "false"
        self.use_local_extrema = "true" if use_local_extrema else "false"
        self.gradient = gradient
        self.pane = pane

        # Time dimension settings.
        self.auto_play = "true" if auto_play else "false"
        self.display_index = "true" if display_index else "false"
        self.min_speed = min_speed
        self.max_speed = max_speed
        self.position = position
        self.speed_step = speed_step
        self.index_steps = index_steps

        # Hard coded defaults for simplicity.
        self.backward_button = "true"
        self.forward_button = "true"
        self.limit_sliders = "true"
        self.limit_minimum_range = 5
        self.loop_button = "true"
        self.speed_slider = "true"
        self.time_slider = "true"
        self.play_button = "true"
        self.play_reverse_button = "true"
        self.time_slider_drag_update = "false"
        self.style_NS = "leaflet-control-timecontrol"

    def render(self, **kwargs: Any) -> None:  # type: ignore[override]
        # The time control goes on the map, also if the layer is in a group.
        self.parent_map = get_obj_in_upper_tree(self, Map)
        super().render(**kwargs)

    def _get_self_bounds(self) -> list[list[float | None]]:
        """
        Computes the bounds of the object itself (not including it's children)
        in the form [[lat_min, lon_min], [lat_max, lon_max]].

        """
        bounds: list[list[float | None]] = [[None, None], [None, None]]
        for points in self.data:
            for point in points:
                bounds = [
                    [
                        none_min(bounds[0][0], point[0]),
                        none_min(bounds[0][1], point[1]),
                    ],
                    [
                        none_max(bounds[1][0], point[0]),
                        none_max(bounds[1][1], point[1]),
                    ],
                ]
        return bounds
