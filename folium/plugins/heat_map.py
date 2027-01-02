import math
import warnings
from collections.abc import Callable, Sequence
from typing import Any, SupportsFloat, TypeVar

from folium.elements import JSCSSMixin
from folium.map import Layer
from folium.template import Template
from folium.utilities import (
    if_pandas_df_convert_to_numpy,
    none_max,
    none_min,
    remove_empty,
    validate_location,
)

_GradientKeyT = TypeVar("_GradientKeyT", bound=float | str)


def _validate_weight(value: SupportsFloat) -> float:
    weight = float(value)
    if not math.isfinite(weight):
        raise ValueError("Heat map weights must be finite (no NaNs or infinities).")
    return weight


def _validate_point(
    point: Sequence[float], convert_weight: Callable[[float], float] = _validate_weight
) -> list[float]:
    if len(point) not in (2, 3):
        raise ValueError("Expected [lat, lng] or [lat, lng, weight] points.")
    return validate_location(point[:2]) + [convert_weight(w) for w in point[2:]]


class HeatMap(JSCSSMixin, Layer):
    """
    Create a Heatmap layer

    Parameters
    ----------
    data : list of points of the form [lat, lng] or [lat, lng, weight]
        The points you want to plot. Points without a weight default to 1
        and can be mixed with weighted points.
        You can also provide a numpy.array of shape (n,2) or (n,3).
    name : string, default None
        The name of the Layer, as it will appear in LayerControls.
    min_opacity  : default 0.5.
        The minimum opacity the heat will start at.
    max_zoom : default 18
        Zoom level where the points reach maximum intensity (as intensity
        scales with zoom), equals maxZoom of the map by default
    radius : int, default 25
        Radius of each "point" of the heatmap
    blur : int, default 15
        Amount of blur
    gradient : dict, default None
        Color gradient config. Defaults to
        {.4: "blue", .6: "cyan", .7: "lime", .8: "yellow", 1: "red"}
    overlay : bool, default True
        Adds the layer as an optional overlay (True) or the base layer (False).
    control : bool, default True
        Whether the Layer will be included in LayerControls.
    show: bool, default True
        Whether the layer will be shown on opening.
    """

    _template = Template("""
        {% macro script(this, kwargs) %}
            var {{ this.get_name() }} = L.heatLayer(
                {{ this.data|tojson }},
                {{ this.options|tojavascript }}
            );
        {% endmacro %}
        """)

    default_js = [
        (
            "leaflet-heat.js",
            "https://cdn.jsdelivr.net/gh/python-visualization/folium@main/folium/templates/leaflet_heat.min.js",
        ),
    ]

    data: list[list[float]]
    options: dict[str, Any]

    def __init__(
        self,
        data: Any,
        name: str | None = None,
        min_opacity: float = 0.5,
        max_zoom: float = 18,
        radius: int = 25,
        blur: int = 15,
        gradient: dict[_GradientKeyT, str] | None = None,
        overlay: bool = True,
        control: bool = True,
        show: bool = True,
        **kwargs: Any,
    ):
        super().__init__(name=name, overlay=overlay, control=control, show=show)
        self._name = "HeatMap"
        data = if_pandas_df_convert_to_numpy(data)
        weights: dict[float, float] = {}

        def convert_weight(value: SupportsFloat) -> float:
            weight = _validate_weight(value)
            # Keep negative zero distinct from positive zero in the output.
            if weight == 0.0 and math.copysign(1.0, weight) < 0:
                return weight
            if len(weights) < 256:
                return weights.setdefault(weight, weight)
            return weights.get(weight, weight)

        self.data = [_validate_point(line, convert_weight) for line in data]
        if kwargs.pop("max_val", None):
            warnings.warn(
                "The `max_val` parameter is no longer necessary. "
                "The largest intensity is calculated automatically.",
                stacklevel=2,
            )
        self.options = remove_empty(
            min_opacity=min_opacity,
            max_zoom=max_zoom,
            radius=radius,
            blur=blur,
            gradient=gradient,
            **kwargs,
        )

    def _get_self_bounds(self) -> list[list[float | None]]:
        """
        Computes the bounds of the object itself (not including it's children)
        in the form [[lat_min, lon_min], [lat_max, lon_max]].

        """

        bounds: list[list[float | None]] = [[None, None], [None, None]]
        for point in self.data:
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
