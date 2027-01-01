from collections.abc import Iterable, Mapping
from typing import Literal, get_args

from branca.element import MacroElement

from folium.folium import Map
from folium.template import Template
from folium.utilities import TypePosition

TypeLegendShape = Literal["square", "circle", "line"]


class Legend(MacroElement):
    """Add a legend that explains the colors on the map.

    Add it to a map to always show it, or to a layer, such as a FeatureGroup,
    to only show it while that layer is on the map.

    For a continuous range of colors, use a colormap from `branca.colormap`.

    Parameters
    ----------
    colors : dict or iterable of tuples
        The labels and their CSS colors, from top to bottom,
        for example `{"Park": "green", "Water": "#3388ff"}`.
    title : str, optional
        Text to show above the labels.
    position : str, default "bottomright"
        The corner of the map to show the legend in: "topleft", "topright",
        "bottomleft" or "bottomright".
    shape : str, default "square"
        The shape that shows each color: "square", "circle" or "line".

    Examples
    --------
    >>> import folium
    >>> from folium.plugins import Legend
    >>> m = folium.Map()
    >>> legend = Legend({"Park": "green", "Water": "#3388ff"}, title="Land use")
    >>> legend.add_to(m)  # doctest: +ELLIPSIS
    <folium.plugins.legend.Legend object at ...>
    """

    _template = Template("""
        {% macro header(this, kwargs) %}
        <style>
            .folium-legend {
                box-sizing: border-box;
                max-height: 50vh;
                overflow: auto;
                padding: 6px 10px;
                background: white;
                border-radius: 5px;
                box-shadow: 0 1px 5px rgba(0, 0, 0, 0.4);
                color: #333;
                font-size: 13px;
                line-height: 20px;
            }
            .folium-legend-title {
                font-weight: bold;
            }
            .folium-legend-item {
                display: flex;
                align-items: center;
            }
            .folium-legend-item i {
                flex: none;
                box-sizing: border-box;
                width: 14px;
                height: 14px;
                margin-right: 8px;
                border: 1px solid rgba(0, 0, 0, 0.3);
                print-color-adjust: exact;
                -webkit-print-color-adjust: exact;
            }
            .folium-legend-circle i {
                border-radius: 50%;
            }
            .folium-legend-line i {
                height: 4px;
                border: none;
            }
        </style>
        {% endmacro %}

        {% macro script(this, kwargs) %}
        var {{ this.get_name() }} = L.control({
            position: {{ this.position|tojson }},
        });
        {{ this.get_name() }}.onAdd = function() {
            const container = L.DomUtil.create(
                "div", "folium-legend folium-legend-" + {{ this.shape|tojson }}
            );
            const title = {{ this.title|tojson }};
            if (title !== null) {
                L.DomUtil.create("div", "folium-legend-title", container)
                    .textContent = title;
            }
            for (const [label, color] of {{ this.colors|tojson }}) {
                const item = L.DomUtil.create("div", "folium-legend-item", container);
                L.DomUtil.create("i", "", item).style.background = color;
                L.DomUtil.create("span", "", item).textContent = label;
            }
            L.DomEvent.disableClickPropagation(container);
            L.DomEvent.disableScrollPropagation(container);
            return container;
        };
        {%- if this.is_in_layer %}
        {{ this._parent.get_name() }}.on("add", function() {
            {{ this.get_name() }}.addTo(this._map);
        });
        {{ this._parent.get_name() }}.on("remove", function() {
            {{ this.get_name() }}.remove();
        });
        if ({{ this._parent.get_name() }}._map) {
            {{ this.get_name() }}.addTo({{ this._parent.get_name() }}._map);
        }
        {%- else %}
        {{ this.get_name() }}.addTo({{ this._parent.get_name() }});
        {%- endif %}
        {% endmacro %}
    """)

    def __init__(
        self,
        colors: Mapping[str, str] | Iterable[tuple[str, str]],
        title: str | None = None,
        position: TypePosition = "bottomright",
        shape: TypeLegendShape = "square",
    ):
        super().__init__()
        self._name = "Legend"
        if position not in get_args(TypePosition):
            raise ValueError(f"position must be one of {get_args(TypePosition)}")
        if shape not in get_args(TypeLegendShape):
            raise ValueError(f"shape must be one of {get_args(TypeLegendShape)}")
        items = colors.items() if isinstance(colors, Mapping) else colors
        self.colors = [(str(label), str(color)) for label, color in items]
        self.title = str(title) if title is not None else None
        self.position = position
        self.shape = shape

    @property
    def is_in_layer(self) -> bool:
        # Markers and paths are Leaflet layers but don't inherit from folium.map.Layer.
        return self._parent is not None and not isinstance(self._parent, Map)
