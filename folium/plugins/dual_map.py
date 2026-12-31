from collections.abc import Sequence
from typing import Any, Literal, Self, cast

from branca.element import Element, Figure, MacroElement

from folium.elements import EventHandler, JSCSSMixin
from folium.folium import Map
from folium.map import Layer, LayerControl
from folium.raster_layers import TileLayer
from folium.template import Template
from folium.utilities import JsCode, TypeBoundsReturn, deep_copy, none_max, none_min


class _DualMapFigure(Figure):
    """Update existing copies before the maps and their plugins render."""

    def __init__(self, copies: dict[Element, Element]):
        super().__init__()
        self._copies = copies

    def render(self, **kwargs: Any) -> str:
        for layer, layer_copy in self._copies.items():
            if isinstance(layer, Layer) and isinstance(layer_copy, Layer):
                # Controls and plugins can also depend on these flags.
                layer_copy.control = layer.control
                layer_copy.show = layer.show
        return super().render(**kwargs)


class DualMap(JSCSSMixin, MacroElement):
    """Create two maps in the same window.

    Adding children to this objects adds them to both maps. You can access
    the individual maps with `DualMap.m1` and `DualMap.m2`.

    Uses the Leaflet plugin Sync: https://github.com/jieter/Leaflet.Sync

    Parameters
    ----------
    location: tuple or list, optional
        Latitude and longitude of center point of the maps.
    layout : {'horizontal', 'vertical'}
        Select how the two maps should be positioned. Either horizontal (left
        and right) or vertical (top and bottom).
    **kwargs
        Keyword arguments are passed to the two Map objects.

    Examples
    --------
    >>> # DualMap accepts the same arguments as Map:
    >>> m = DualMap(location=(0, 0), tiles="OpenStreetMap", zoom_start=5)
    >>> # Add the same marker to both maps:
    >>> Marker((0, 0)).add_to(m)
    >>> # The individual maps are attributes called `m1` and `m2`:
    >>> Marker((0, 1)).add_to(m.m1)
    >>> LayerControl().add_to(m)
    >>> m.save("map.html")

    """

    _template = Template("""
        {% macro script(this, kwargs) %}
            {{ this.m1.get_name() }}.sync({{ this.m2.get_name() }});
            {{ this.m2.get_name() }}.sync({{ this.m1.get_name() }});
        {% endmacro %}
    """)

    default_js = [
        (
            "Leaflet.Sync",
            "https://cdn.jsdelivr.net/gh/jieter/Leaflet.Sync@0.2.4/L.Map.Sync.min.js",
        )
    ]

    m1: Map
    m2: Map
    children_for_m2: list[tuple[Element, str | None, int]]
    children_for_m2_copied: list[str]
    _copies_for_m2: dict[Element, Element]

    def __init__(
        self,
        location: Sequence[float] | None = None,
        layout: Literal["horizontal", "vertical"] = "horizontal",
        **kwargs: Any,
    ):
        super().__init__()
        for key in ("width", "height", "left", "top", "position"):
            assert key not in kwargs, f"Argument {key} cannot be used with  DualMap."
        if layout not in ("horizontal", "vertical"):
            raise ValueError(
                f"Undefined option for argument `layout`: {layout}. "
                "Use either 'horizontal' or 'vertical'."
            )
        width = "50%" if layout == "horizontal" else "100%"
        height = "100%" if layout == "horizontal" else "50%"
        self._copies_for_m2 = {}
        self.m1 = Map(
            location=location,
            width=width,
            height=height,
            left="0%",
            top="0%",
            position="absolute",
            **kwargs,
        )
        if isinstance(kwargs.get("tiles"), TileLayer):
            # A layer can only be on one map, so the second map gets a copy.
            kwargs["tiles"] = deep_copy(kwargs["tiles"], self._copies_for_m2)
        self.m2 = Map(
            location=location,
            width=width,
            height=height,
            left="50%" if layout == "horizontal" else "0%",
            top="0%" if layout == "horizontal" else "50%",
            position="absolute",
            **kwargs,
        )
        figure = _DualMapFigure(self._copies_for_m2)
        figure.add_child(self.m1)
        figure.add_child(self.m2)
        # Important: add self to Figure last.
        figure.add_child(self)
        self.children_for_m2 = []
        self.children_for_m2_copied = []  # list with ids

    def _repr_html_(self, **kwargs: Any) -> str:
        """Displays the HTML Map in a Jupyter notebook."""
        if self._parent is None:
            self.add_to(Figure())
            self._parent: Figure
            out = self._parent._repr_html_(**kwargs)
            self._parent = None
        else:
            out = self._parent._repr_html_(**kwargs)
        return out

    def add_child(
        self,
        child: Element,
        name: str | None = None,
        index: int | None = None,
    ) -> Self:
        """Add object `child` to the first map and store it for the second."""
        self.m1.add_child(child, name, index)
        if index is None:
            # Shared children only appear in m2 after rendering.
            pending = len(self.children_for_m2) - len(self.children_for_m2_copied)
            index = len(self.m2._children) + pending
        self.children_for_m2.append((child, name, index))
        return self

    def on(self, **event_map: JsCode) -> None:
        """Add event handlers to both maps at once"""
        self._add(once=False, **event_map)

    def once(self, **event_map: JsCode) -> None:
        """Add event handlers to both maps at once"""
        self._add(once=True, **event_map)

    def _add(self, once: bool, **event_map: JsCode) -> None:
        for event_type, handler in event_map.items():
            # Copy the handler with the layers so JsCode refers to each map's own layers.
            self.add_child(EventHandler(event_type, handler, once))

    def render(self, **kwargs: Any) -> None:  # type: ignore[override]
        super().render(**kwargs)

        for child, name, index in self.children_for_m2:
            if child._id in self.children_for_m2_copied:
                # This map has been rendered before, child was copied already.
                continue
            child_copy = deep_copy(child, self._copies_for_m2)
            if isinstance(child_copy, LayerControl):
                child_copy.reset()
            self.m2.add_child(child_copy, name, index)
            # m2 has already been rendered, so render the child here:
            child_copy.render(**kwargs)
            self.children_for_m2_copied.append(child._id)

        self._keep_copies_in_front()

    def _keep_copies_in_front(self) -> None:
        """Let the second map keep its own copies of the shared layers in front."""
        layers = self.m2.objects_to_stay_in_front
        copies = [
            cast(Layer, self._copies_for_m2.get(layer, layer)) for layer in layers
        ]
        if copies == layers:
            return
        self.m2.objects_to_stay_in_front = copies
        # m2 has already been rendered, so replace its script:
        figure = self.get_root()
        assert isinstance(figure, Figure)
        script = self.m2._template.module.script(self.m2, {})
        figure.script.add_child(Element(script), name=self.m2.get_name())

    def _get_self_bounds(self) -> TypeBoundsReturn:
        """Include both maps, which are siblings of DualMap in the figure."""
        sw1, ne1 = self.m1.get_bounds()
        sw2, ne2 = self.m2.get_bounds()
        return [
            [none_min(sw1[0], sw2[0]), none_min(sw1[1], sw2[1])],
            [none_max(ne1[0], ne2[0]), none_max(ne1[1], ne2[1])],
        ]

    def fit_bounds(self, *args: Any, **kwargs: Any) -> None:
        for m in (self.m1, self.m2):
            m.fit_bounds(*args, **kwargs)

    def keep_in_front(self, *args: Layer) -> None:
        for m in (self.m1, self.m2):
            m.keep_in_front(*args)
