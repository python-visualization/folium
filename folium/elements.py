from collections.abc import Callable
from functools import wraps
from typing import Any, Literal, TypeVar

from branca.element import (
    CssLink,
    Element,  # NoQA: F401  needed as a reexport
    Figure,
    JavascriptLink,
    MacroElement,
)

from folium.template import Template
from folium.utilities import JsCode, camelize

_MethodT = TypeVar("_MethodT", bound=Callable[..., None])


def leaflet_method(fn: _MethodT) -> _MethodT:
    @wraps(fn)
    def inner(self, *args, **kwargs):
        self.add_child(MethodCall(self, fn.__name__, *args, **kwargs))

    return inner  # type: ignore[return-value]


class JSCSSMixin(MacroElement):
    """Render links to external Javascript and CSS resources."""

    default_js: list[tuple[str, str]] = []
    default_css: list[tuple[str, str]] = []

    # Since this is typically used as a mixin, we cannot
    # override the _template member variable here. It would
    # be overwritten by any subclassing class that also has
    # a _template variable.
    def render(self, **kwargs: Any) -> None:  # type: ignore[override]
        figure = self.get_root()
        assert isinstance(
            figure, Figure
        ), "You cannot render this Element if it is not in a Figure."

        self._add_links_to_header(figure)

        super().render(**kwargs)

    def _add_links_to_header(self, figure: Figure) -> None:
        """Add the JS and CSS links of this element to the header of the figure.

        A link replaces an earlier one with the same name, so that each resource
        is loaded once. A script and a stylesheet never replace each other.
        """
        for name, url in self.default_js:
            if isinstance(figure.header._children.get(name), CssLink):
                name = f"{name}_js"
            figure.header.add_child(JavascriptLink(url), name=name)

        for name, url in self.default_css:
            if isinstance(figure.header._children.get(name), JavascriptLink):
                name = f"{name}_css"
            figure.header.add_child(CssLink(url), name=name)

    def add_css_link(self, name: str, url: str) -> None:
        """Add or update css resource link."""
        self._add_link(name, url, "default_css")

    def add_js_link(self, name: str, url: str) -> None:
        """Add or update JS resource link."""
        self._add_link(name, url, "default_js")

    def _add_link(
        self,
        name: str,
        url: str,
        attr: Literal["default_js", "default_css"],
    ) -> None:
        """Modify a css or js link on this instance only.

        ``default_js`` and ``default_css`` are class-level lists shared by every
        instance, so the list is copied and set on the instance instead of being
        changed in place.

        If `name` does not exist, the link will be appended
        """
        links = list(getattr(self, attr))
        for i, pair in enumerate(links):
            if pair[0] == name:
                links[i] = (name, url)
                break
        else:
            links.append((name, url))
        setattr(self, attr, links)


class EventHandler(MacroElement):
    '''
    Add javascript event handlers.

    Examples
    --------
    >>> import folium
    >>> from folium.utilities import JsCode
    >>>
    >>> m = folium.Map()
    >>>
    >>> geo_json_data = {
    ...     "type": "FeatureCollection",
    ...     "features": [
    ...         {
    ...             "type": "Feature",
    ...             "geometry": {
    ...                 "type": "Polygon",
    ...                 "coordinates": [
    ...                     [
    ...                         [100.0, 0.0],
    ...                         [101.0, 0.0],
    ...                         [101.0, 1.0],
    ...                         [100.0, 1.0],
    ...                         [100.0, 0.0],
    ...                     ]
    ...                 ],
    ...             },
    ...             "properties": {"prop1": {"title": "Somewhere on Sumatra"}},
    ...         }
    ...     ],
    ... }
    >>>
    >>> g = folium.GeoJson(geo_json_data).add_to(m)
    >>>
    >>> highlight = JsCode("""
    ...    function highlight(e) {
    ...        e.target.original_color = e.layer.options.color;
    ...        e.target.setStyle({ color: "green" });
    ...    }
    ... """)
    >>>
    >>> reset = JsCode("""
    ...    function reset(e) {
    ...       e.target.setStyle({ color: e.target.original_color });
    ...    }
    ... """)
    >>>
    >>> g.add_child(EventHandler("mouseover", highlight))
    >>> g.add_child(EventHandler("mouseout", reset))
    '''

    _template = Template("""
        {% macro script(this, kwargs) %}
            {{ this._parent.get_name()}}.{{ this.method }}(
                {{ this.event|tojson}},
                {{ this.handler.js_code }}
            );
        {% endmacro %}
        """)

    event: str
    handler: JsCode
    method: Literal["once", "on"]

    def __init__(self, event: str, handler: JsCode, once: bool = False):
        super().__init__()
        self._name = "EventHandler"
        self.event = event
        self.handler = handler
        self.method = "once" if once else "on"


class ElementAddToElement(MacroElement):
    """Abstract class to add an element to another element."""

    _template = Template("""
        {% macro script(this, kwargs) %}
            {{ this.element_name }}.addTo({{ this.element_parent_name }});
        {% endmacro %}
    """)

    element_name: str
    element_parent_name: str

    def __init__(self, element_name: str, element_parent_name: str):
        super().__init__()
        self.element_name = element_name
        self.element_parent_name = element_parent_name

    def render(self, **kwargs: Any) -> None:  # type: ignore[override]
        figure = self.get_root()
        assert isinstance(
            figure, Figure
        ), "You cannot render this Element if it is not in a Figure."
        script = self._template.module.__dict__.get("script", None)
        if script is not None:
            figure.script.add_child(
                Element(script(self, kwargs)),
                name=f"{self.element_name}_add_to_{self.element_parent_name}",
            )


class ShowColorMapWithLayer(MacroElement):
    """Show the legend of a colormap only while a layer is on the map.

    If a colormap is used by multiple layers, its legend is shown while at least
    one of those layers is on the map.
    """

    _template = Template("""
        {% macro script(this, kwargs) %}
        {
            const map = {{ this.map_name }};
            const layer = {{ this.layer_name }};
            const colormap = {{ this.colormap_name }};
            colormap.layers = (colormap.layers || []).concat(layer);
            const updateLegend = function() {
                const show = colormap.layers.some((item) => map.hasLayer(item));
                colormap.svg.style("display", show ? null : "none");
            };
            layer.on("add remove", updateLegend);
            updateLegend();
        }
        {% endmacro %}
    """)

    map_name: str
    layer_name: str
    colormap_name: str

    def __init__(self, map_name: str, layer_name: str, colormap_name: str):
        super().__init__()
        self._name = "ShowColorMapWithLayer"
        self.map_name = map_name
        self.layer_name = layer_name
        self.colormap_name = colormap_name

    def render(self, **kwargs: Any) -> None:  # type: ignore[override]
        figure = self.get_root()
        assert isinstance(
            figure, Figure
        ), "You cannot render this Element if it is not in a Figure."
        figure.script.add_child(
            Element(self._template.module.__dict__["script"](self, kwargs)),
            # make sure each combination gets rendered only once
            name=f"show_{self.colormap_name}_with_{self.layer_name}",
            # if it was rendered before, move it after everything rendered since
            index=len(figure.script._children),
        )


class IncludeStatement(MacroElement):
    """Generate an include statement on a class."""

    _template = Template("""
        {{ this.leaflet_class_name }}.include(
            {{ this.options | tojavascript }}
        )
    """)

    leaflet_class_name: str
    options: dict[str, Any]

    def __init__(self, leaflet_class_name: str, **kwargs: Any):
        super().__init__()
        self.leaflet_class_name = leaflet_class_name
        self.options = kwargs

    def render(self, **kwargs: Any) -> None:  # type: ignore[override]
        return super().render(**kwargs)


class MethodCall(MacroElement):
    """Abstract class to add an element to another element."""

    _template = Template("""
        {% macro script(this, kwargs) %}
            {{ this.target }}.{{ this.method }}(
                {% for arg in this.args %}
                    {{ arg | tojavascript }},
                {% endfor %}
                {{ this.kwargs | tojavascript }}
            );
        {% endmacro %}
    """)

    target: str
    method: str
    args: tuple[Any, ...]
    kwargs: dict[str, Any]

    def __init__(self, target: MacroElement, method: str, *args: Any, **kwargs: Any):
        super().__init__()
        self.target = target.get_name()
        self.method = camelize(method)
        self.args = args
        self.kwargs = kwargs
