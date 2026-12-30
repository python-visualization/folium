"""
Classes for drawing maps.

"""

import math
import warnings
from collections import OrderedDict, defaultdict
from collections.abc import Callable, Sequence
from typing import TYPE_CHECKING, Any, Generic, Literal, Self, TypeVar, cast

from branca.colormap import ColorMap
from branca.element import Element, Figure, Html, MacroElement

from folium.elements import (
    ElementAddToElement,
    EventHandler,
    IncludeStatement,
    ShowColorMapWithLayer,
)
from folium.font_awesome import extra_classes_for_icon
from folium.template import Template
from folium.utilities import (
    JsCode,
    TypeBounds,
    TypeBoundsReturn,
    TypeJsonValue,
    TypeJsonValueNoNone,
    escape_backticks,
    get_obj_in_upper_tree,
    missing_to_nan,
    parse_options,
    remove_empty,
    validate_location,
)

_T_co = TypeVar("_T_co", covariant=True)


class classproperty(Generic[_T_co]):
    f: Callable[[type], _T_co]

    def __init__(self, f: Callable[[type], _T_co]):
        self.f = f

    def __get__(self, obj: object | None, owner: type) -> _T_co:
        return self.f(owner)


if TYPE_CHECKING:
    from folium.features import DivIcon


class Class(MacroElement):
    """The root class of the leaflet class hierarchy"""

    _includes: defaultdict[type, dict[str, Any]] = defaultdict(dict)
    # Leaflet classes that have another name than the Folium class.
    _leaflet_names: dict[str, str] = {
        "GeoJson": "GeoJSON",
        "WmsTileLayer": "TileLayer.WMS",
    }

    @classmethod
    def include(cls, **kwargs: Any) -> None:
        cls._includes[cls].update(**kwargs)

    @classproperty
    def includes(cls: type["Class"]) -> dict[str, Any]:
        return cls._includes[cls]

    @property
    def leaflet_class_name(self) -> str:
        # TODO: I did not check all Folium classes to see if
        # this holds up. This breaks at least for CustomIcon.
        return f"L.{self._leaflet_names.get(self._name, self._name)}"

    def render(self, **kwargs: Any) -> None:  # type: ignore[override]
        figure = self.get_root()
        assert isinstance(
            figure, Figure
        ), "You cannot render this Element if it is not in a Figure."
        if self.includes:
            stmt = IncludeStatement(self.leaflet_class_name, **self.includes)
            name = self._name + "_includes"
            rendered = list(figure.script._children)
            if name in rendered:
                # It stays where it is, before the first element of the class.
                index = None
            elif self.get_name() in rendered:
                # This figure was rendered before without the include.
                index = rendered.index(self.get_name())
            else:
                index = -1
            # A bit weird. I tried adding IncludeStatement directly to both
            # figure and script, but failed. So we render this ourself.
            figure.script.add_child(
                Element(stmt._template.render(this=stmt, kwargs=self.includes)),
                # make sure each class include gets rendered only once
                name=name,
                index=index,
            )
        super().render(**kwargs)


class Evented(Class):
    """The base class for Layer and Map

    Adds the `on` and `once` methods for event handling capabilities.

    See https://leafletjs.com/reference-1.9.4.html#evented for
    more in depth documentation. Please note that we have
    only added the `on(<Object> eventMap)` variant of this
    method using python keyword arguments.
    """

    def on(self, **event_map: JsCode) -> None:
        self._add(once=False, **event_map)

    def once(self, **event_map: JsCode) -> None:
        self._add(once=True, **event_map)

    def _add(self, once: bool, **event_map: JsCode) -> None:
        for event_type, handler in event_map.items():
            self.add_child(EventHandler(event_type, handler, once))


class Layer(Evented):
    """An abstract class for everything that is a Layer on the map.
    It will be used to define whether an object will be included in
    LayerControls.

    If you add a colormap to a layer, its legend is only shown while the
    layer is on the map.

    Parameters
    ----------
    name : string, default None
        The name of the Layer, as it will appear in LayerControls
    overlay : bool, default False
        Adds the layer as an optional overlay (True) or the base layer (False).
    control : bool, default True
        Whether the Layer will be included in LayerControls.
    show: bool, default True
        Whether the layer will be shown on opening.
    """

    _parent: Element
    layer_name: str
    overlay: bool
    control: bool
    show: bool

    def __init__(
        self,
        name: str | None = None,
        overlay: bool = False,
        control: bool = True,
        show: bool = True,
    ):
        super().__init__()
        self.layer_name = name if name is not None else self.get_name()
        self.overlay = overlay
        self.control = control
        self.show = show

    def render(self, **kwargs: Any) -> None:  # type: ignore[override]
        if self.show:
            self.add_child(
                ElementAddToElement(
                    element_name=self.get_name(),
                    element_parent_name=self._parent.get_name(),
                ),
                name=self.get_name() + "_add",
            )
        self._show_colormaps_with_layer()
        super().render(**kwargs)

    def _show_colormaps_with_layer(self) -> None:
        """Tie the legends of colormaps in this layer to the layer's visibility."""
        colormaps = [c for c in self._children.values() if isinstance(c, ColorMap)]
        if not colormaps:
            return

        from folium.folium import Map  # avoid a circular import

        parent_map = get_obj_in_upper_tree(self, Map)
        for colormap in colormaps:
            # In Leaflet a legend is a control, which can only be added to a map.
            colormap._parent = parent_map
            self.add_child(
                ShowColorMapWithLayer(
                    map_name=parent_map.get_name(),
                    layer_name=self.get_name(),
                    colormap_name=colormap.get_name(),
                ),
                name=colormap.get_name() + "_show",
            )


class FeatureGroup(Layer):
    """
    Create a FeatureGroup layer ; you can put things in it and handle them
    as a single layer.  For example, you can add a LayerControl to
    tick/untick the whole group.

    Parameters
    ----------
    name : str, default None
        The name of the featureGroup layer.
        It will be displayed in the LayerControl.
        If None get_name() will be called to get the technical (ugly) name.
    overlay : bool, default True
        Whether your layer will be an overlay (ticked with a check box in
        LayerControls) or a base layer (ticked with a radio button).
    control: bool, default True
        Whether the layer will be included in LayerControls.
    show: bool, default True
        Whether the layer will be shown on opening.
    **kwargs
        Additional (possibly inherited) options. See
        https://leafletjs.com/reference-1.9.4.html#featuregroup

    """

    _template = Template("""
        {% macro script(this, kwargs) %}
            var {{ this.get_name() }} = L.featureGroup(
                [],
                {{ this.options|tojavascript }}
            );
        {% endmacro %}
        """)

    tile_name: str
    options: dict[str, TypeJsonValueNoNone]

    def __init__(
        self,
        name: str | None = None,
        overlay: bool = True,
        control: bool = True,
        show: bool = True,
        **kwargs: TypeJsonValue,
    ):
        super().__init__(name=name, overlay=overlay, control=control, show=show)
        self._name = "FeatureGroup"
        self.tile_name = name if name is not None else self.get_name()
        self.options = remove_empty(**kwargs)


class LayerGroup(Layer):
    """
    Create a LayerGroup layer ; you can put things in it and handle them
    as a single layer.  For example, you can add a LayerControl to
    tick/untick the whole group.

    LayerGroup is the base class of FeatureGroup in Leaflet.
    Both groups accept custom options for use in JavaScript code.

    Parameters
    ----------
    name : str, default None
        The name of the layer group layer.
        It will be displayed in the LayerControl.
        If None get_name() will be called to get the technical (ugly) name.
    overlay : bool, default True
        Whether your layer will be an overlay (ticked with a check box in
        LayerControls) or a base layer (ticked with a radio button).
    control: bool, default True
        Whether the layer will be included in LayerControls.
    show: bool, default True
        Whether the layer will be shown on opening.
    **kwargs
        Additional (possibly inherited) options. See
        https://leafletjs.com/reference-1.9.4.html#layergroup

    """

    _template = Template("""
        {% macro script(this, kwargs) %}
            var {{ this.get_name() }} = L.layerGroup(
                [],
                {{ this.options|tojavascript }}
            );
        {% endmacro %}
        """)

    tile_name: str
    options: dict[str, TypeJsonValueNoNone]

    def __init__(
        self,
        name: str | None = None,
        overlay: bool = True,
        control: bool = True,
        show: bool = True,
        **kwargs: TypeJsonValue,
    ):
        super().__init__(name=name, overlay=overlay, control=control, show=show)
        self._name = "LayerGroup"
        self.tile_name = name if name is not None else self.get_name()
        self.options = remove_empty(**kwargs)


class LayerControl(MacroElement):
    """
    Creates a LayerControl object to be added on a folium map.

    This object should be added to a Map object. Only Layer children
    of Map are included in the layer control.

    Note
    ----
    The LayerControl should be added last to the map.
    Otherwise, the LayerControl and/or the controlled layers may not appear.

    Parameters
    ----------
    position : str
          The position of the control (one of the map corners), can be
          'topleft', 'topright', 'bottomleft' or 'bottomright'
          default: 'topright'
    collapsed : bool, default True
          If true the control will be collapsed into an icon and expanded on
          mouse hover or touch.
    autoZIndex : bool, default True
          If true the control assigns zIndexes in increasing order to all of
          its layers so that the order is preserved when switching them on/off.
    draggable: bool, default False
          By default the layer control has a fixed position. Set this argument
          to True to allow dragging the control around.
    remember: bool, default False
          Set this argument to True to store the selected layers in the
          browser, and select them again when the page is opened or refreshed.
          This works for the same page and the same layer names.
    **kwargs
        Additional (possibly inherited) options. See
        https://leafletjs.com/reference-1.9.4.html#control-layers

    """

    _template = Template("""
        {% macro script(this,kwargs) %}
            var {{ this.get_name() }}_layers = {
                base_layers : {
                    {%- for key, val in this.base_layers.items() %}
                    {{ key|tojson }} : {{val}},
                    {%- endfor %}
                },
                overlays :  {
                    {%- for key, val in this.overlays.items() %}
                    {{ key|tojson }} : {{val}},
                    {%- endfor %}
                },
            };
            let {{ this.get_name() }} = L.control.layers(
                {{ this.get_name() }}_layers.base_layers,
                {{ this.get_name() }}_layers.overlays,
                {{ this.options|tojavascript }}
            ).addTo({{this._parent.get_name()}});

            {%- if this.draggable %}
            new L.Draggable({{ this.get_name() }}.getContainer()).enable();
            {%- endif %}

            {%- if this.remember %}
            (function(map, groups) {
                const allNames = groups.map((group) => group.map(([name]) => name));
                const key = "folium_layers_" + location.pathname
                    + JSON.stringify(allNames);
                let selected = null;
                try {
                    selected = JSON.parse(localStorage.getItem(key));
                } catch (error) {
                    console.warn("Cannot read the selected layers.", error);
                }
                const isValid = Array.isArray(selected)
                    && groups.every((group, i) => Array.isArray(selected[i]));
                if (isValid) {
                    groups.forEach(function(group, i) {
                        const isSelected = ([name]) => selected[i].includes(name);
                        group.filter((item) => !isSelected(item))
                            .forEach(([name, layer]) => map.removeLayer(layer));
                        group.filter(isSelected)
                            .forEach(([name, layer]) => map.addLayer(layer));
                    });
                }
                map.on("baselayerchange overlayadd overlayremove", function() {
                    const names = groups.map((group) => group
                        .filter(([name, layer]) => map.hasLayer(layer))
                        .map(([name]) => name));
                    try {
                        localStorage.setItem(key, JSON.stringify(names));
                    } catch (error) {
                        console.warn("Cannot store the selected layers.", error);
                    }
                });
            })({{ this._parent.get_name() }}, [
                {%- for layers in (this.base_layers, this.overlays) %}
                [
                    {%- for name, layer in layers.items() %}
                    [{{ name|tojson }}, {{ layer }}],
                    {%- endfor %}
                ],
                {%- endfor %}
            ]);
            {%- endif %}

        {% endmacro %}
        """)

    _parent: Element
    options: dict[str, TypeJsonValueNoNone]
    draggable: bool
    remember: bool
    base_layers: OrderedDict[str, str]
    overlays: OrderedDict[str, str]

    def __init__(
        self,
        position: str = "topright",
        collapsed: bool = True,
        autoZIndex: bool = True,
        draggable: bool = False,
        remember: bool = False,
        **kwargs: TypeJsonValue,
    ):
        super().__init__()
        self._name = "LayerControl"
        self.options = remove_empty(
            position=position, collapsed=collapsed, autoZIndex=autoZIndex, **kwargs
        )
        self.draggable = draggable
        self.remember = remember
        self.base_layers = OrderedDict()
        self.overlays = OrderedDict()

    def reset(self) -> None:
        self.base_layers = OrderedDict()
        self.overlays = OrderedDict()

    def render(self, **kwargs: Any) -> None:  # type: ignore[override]
        """Renders the HTML representation of the element."""
        self.reset()
        for item in self._parent._children.values():
            if not isinstance(item, Layer) or not item.control:
                continue
            key = item.layer_name
            if not item.overlay:
                self.base_layers[key] = item.get_name()
            else:
                self.overlays[key] = item.get_name()
        super().render()


class Icon(MacroElement):
    """
    Creates an Icon object that will be rendered
    using Leaflet.awesome-markers.

    Parameters
    ----------
    color : str, default 'blue'
        The color of the marker. You can use:

            ['red', 'blue', 'green', 'purple', 'orange', 'darkred',
             'lightred', 'beige', 'darkblue', 'darkgreen', 'cadetblue',
             'darkpurple', 'white', 'pink', 'lightblue', 'lightgreen',
             'gray', 'black', 'lightgray']

        or a hex color code such as '#00A6A6'.

    icon_color : str, default 'white'
        The color of the drawing on the marker. You can use colors above,
        or an html color code.
    icon : str, default 'info-sign'
        The name of the marker sign.
        See Font-Awesome website to choose yours.
        Warning : depending on the icon you choose you may need to adapt
        the `prefix` as well.
    angle : int or float, default 0
        The icon will be rotated by this amount of degrees, clockwise and
        rounded to whole degrees. Negative values rotate counterclockwise.
    prefix : str, default 'glyphicon'
        The prefix states the source of the icon. 'fa' for font-awesome or
        'glyphicon' for bootstrap 3. Font Awesome brand icons (for example
        'fa-bluetooth') automatically get the 'fa-brands' class required by
        Font Awesome 6.

    https://github.com/lvoogdt/Leaflet.awesome-markers

    """

    _template = Template("""
        {% macro script(this, kwargs) %}
            var {{ this.get_name() }} = L.AwesomeMarkers.icon(
                {{ this.options|tojavascript }}
            );
        {% endmacro %}

        {% macro header(this, kwargs) %}
            {% if this.is_hex %}
            <style>
                /* Replace the sprite image with a pin of the same size in the given color.
                   Leaflet positions the marker with an inline transform, so the pin is a
                   rotated pseudo-element behind the icon. */
                .awesome-marker-icon-{{ this.color_name }} {
                    background-image: none;
                }
                .awesome-marker-icon-{{ this.color_name }}::before {
                    content: "";
                    position: absolute;
                    z-index: -1;
                    left: 3px;
                    top: 4px;
                    width: 29px;
                    height: 29px;
                    background-color: {{ this.color }};
                    border-radius: 50% 50% 50% 0;
                    transform: scaleY(1.14) rotate(-45deg);
                    box-shadow: inset 0 0 0 1px rgba(0, 0, 0, 0.25);
                }
            </style>
            {% endif %}
        {% endmacro %}
        """)
    color_options = {
        "red",
        "darkred",
        "lightred",
        "orange",
        "beige",
        "green",
        "darkgreen",
        "lightgreen",
        "blue",
        "darkblue",
        "cadetblue",
        "lightblue",
        "purple",
        "darkpurple",
        "pink",
        "white",
        "gray",
        "lightgray",
        "black",
    }

    is_hex: bool
    color: str
    color_name: str
    options: dict[str, TypeJsonValueNoNone]

    def __init__(
        self,
        color: str = "blue",
        icon_color: str = "white",
        icon: str = "info-sign",
        angle: float = 0,
        prefix: str = "glyphicon",
        **kwargs: TypeJsonValue,
    ):
        super().__init__()
        self._name = "Icon"

        # 1. Determine if the input is a hex color
        self.is_hex = (
            isinstance(color, str) and color.startswith("#") and len(color) in (4, 7)
        )
        self.color = color

        # 2. Strip the '#' for the CSS class name generation
        self.color_name = color[1:] if self.is_hex else color

        # 3. Allow hex codes to pass the warning check
        if color not in self.color_options and not self.is_hex:
            warnings.warn(
                f"color argument of Icon should be one of: {self.color_options} or a valid hex code.",
                stacklevel=2,
            )

        # 4. The stylesheet only has classes for whole degrees up to 360
        angle = float(missing_to_nan(angle))
        angle = round(angle) % 360 if math.isfinite(angle) else 0

        # 5. Pass the stripped color_name to the JavaScript options
        self.options = remove_empty(
            marker_color=self.color_name,
            icon_color=icon_color,
            icon=icon,
            prefix=prefix,
            extra_classes=extra_classes_for_icon(prefix, icon, f"fa-rotate-{angle}"),
            **kwargs,
        )


class Marker(MacroElement):
    """
    Create a simple stock Leaflet marker on the map, with optional
    popup text or Vincent visualization.

    Parameters
    ----------
    location: tuple or list
        Latitude and Longitude of Marker (Northing, Easting)
    popup: string or folium.Popup, default None
        Label for the Marker; either an escaped HTML string to initialize
        folium.Popup or a folium.Popup instance.
    tooltip: str or folium.Tooltip, default None
        Display a text when hovering over the object.
    icon: Icon, CustomIcon or DivIcon, optional
        the Icon plugin to use to render the marker.
    draggable: bool, default False
        Set to True to be able to drag the marker around the map.

    Returns
    -------
    Marker names and HTML in obj.template_vars

    Examples
    --------
    >>> Marker(location=[45.5, -122.3], popup="Portland, OR")
    >>> Marker(location=[45.5, -122.3], popup=Popup("Portland, OR"))
    # If the popup label has characters that need to be escaped in HTML
    >>> Marker(
    ...     location=[45.5, -122.3],
    ...     popup=Popup("Mom & Pop Arrow Shop >>", parse_html=True),
    ... )
    """

    _template = Template("""
        {% macro script(this, kwargs) %}
            var {{ this.get_name() }} = L.marker(
                {{ this.location|tojson }},
                {{ this.options|tojavascript }}
            ).addTo({{ this._parent.get_name() }});
        {% endmacro %}
        """)

    location: list[float] | None
    options: dict[str, TypeJsonValueNoNone]
    icon: "Icon | DivIcon | None"

    class SetIcon(MacroElement):
        """Set the icon of a marker after both are created."""

        # Leaflet reuses the current <img> element when the new icon is also an
        # image, and keeps its inline size and margins if the new icon does not
        # set them. Clear them first, so an icon without `icon_size` keeps the
        # natural size of its image instead of the size of the default icon.
        _template = Template("""
            {% macro script(this, kwargs) %}
                {
                    const element = {{ this.marker.get_name() }}.getElement();
                    if (element) {
                        element.style.width = "";
                        element.style.height = "";
                        element.style.marginLeft = "";
                        element.style.marginTop = "";
                    }
                }
                {{ this.marker.get_name() }}.setIcon({{ this.icon.get_name() }});
            {% endmacro %}
        """)

        marker: "Marker"
        icon: "Icon | DivIcon"

        def __init__(self, marker: "Marker", icon: "Icon | DivIcon"):
            super().__init__()
            self._name = "SetIcon"
            self.marker = marker
            self.icon = icon

        def render(self, **kwargs: Any) -> None:  # type: ignore[override]
            figure = self.marker.get_root()
            assert isinstance(
                figure, Figure
            ), "You cannot render this Element if it is not in a Figure."
            script = self._template.module.__dict__.get("script", None)
            if script is not None:
                figure.script.add_child(
                    Element(script(self, kwargs)),
                    name=f"{self.marker.get_name()}_set_icon",
                )

    def __init__(
        self,
        location: Sequence[float] | None = None,
        popup: "Popup | str | None" = None,
        tooltip: "Tooltip | str | None" = None,
        icon: "Icon | DivIcon | None" = None,
        draggable: bool = False,
        **kwargs: TypeJsonValue,
    ):
        super().__init__()
        self._name = "Marker"
        self.location = validate_location(location) if location is not None else None
        self.options = remove_empty(
            draggable=draggable or None, autoPan=draggable or None, **kwargs
        )
        # this attribute is not used by Marker, but by GeoJson
        self.icon = None
        if icon is not None:
            self.set_icon(icon)
        if popup is not None:
            self.add_child(popup if isinstance(popup, Popup) else Popup(str(popup)))
        if tooltip is not None:
            self.add_child(
                tooltip if isinstance(tooltip, Tooltip) else Tooltip(str(tooltip))
            )

    def _get_self_bounds(self) -> TypeBoundsReturn:
        """Computes the bounds of the object itself.

        Because a marker has only single coordinates, we repeat them.
        """
        assert self.location is not None
        return cast(TypeBoundsReturn, [self.location, self.location])

    def render(self) -> None:  # type: ignore[override]
        if self.location is None:
            raise ValueError(
                f"{self._name} location must be assigned when added directly to map."
            )
        super().render()
        if self.icon:
            self.SetIcon(marker=self, icon=self.icon).render()

    def set_icon(self, icon: "Icon | DivIcon") -> None:
        """Set the icon for this Marker"""
        if self.icon is not None and self.icon is not icon:
            # Replacing a script in place would call setIcon before the new
            # icon is defined. Let the next render append the call after it.
            figure = self.get_root()
            if isinstance(figure, Figure):
                figure.script._children.pop(f"{self.get_name()}_set_icon", None)
        super().add_child(icon)
        self.icon = icon

    def add_child(
        self, child: Element, name: str | None = None, index: int | None = None
    ) -> Self:
        import folium.features as features

        if isinstance(child, (Icon, features.CustomIcon, features.DivIcon)):
            self.set_icon(child)
        else:
            super().add_child(child, name, index)
        return self


class Popup(MacroElement):
    """Create a Popup instance that can be linked to a Layer.

    Parameters
    ----------
    html: string or Element
        Content of the Popup. If the argument is of a different type it will be
        converted to str.
    parse_html: bool, default False
        True if the popup is a template that needs to the rendered first.
    max_width: int for pixels or text for percentages, default '100%'
        The maximal width of the popup.
    show: bool, default False
        True renders the popup open on page load.
    sticky: bool, default False
        True prevents map and other popup clicks from closing.
    lazy: bool, default False
        True only loads the Popup content when the popup is opened for the
        first time.
    """

    _template = Template("""
        var {{this.get_name()}} = L.popup({{ this.options|tojavascript }});

        {% set multiple = this.html._children|length > 1 %}
        {% set lazy = this.lazy and this.html._children %}
        {% if lazy %}
            {{ this._parent.get_name() }}.once('popupopen', function() {
        {% endif %}
        {% if multiple %}
            var {{ this.get_name() }}_content = document.createElement('div');
        {% endif %}
        {% for name, element in this.html._children.items() %}
            var {{ name }} = $(`{{ element.render(**kwargs)|escape_backticks }}`)[0];
            {% if multiple %}
                if ({{ name }}) {
                    {{ this.get_name() }}_content.appendChild({{ name }});
                }
            {% else %}
                {{ this.get_name() }}.setContent({{ name }});
            {% endif %}
        {% endfor %}
        {% if multiple %}
            {{ this.get_name() }}.setContent({{ this.get_name() }}_content);
        {% endif %}
        {% if lazy %}
            {# These use the content above, so they can't run before it exists. #}
            {% for name, element in this.script._children.items() %}
                {{element.render()}}
            {% endfor %}
            });
        {% endif %}

        {{ this._parent.get_name() }}.bindPopup({{ this.get_name() }})
        {% if this.show %}.openPopup(){% endif %};
        {% if this.show %}
            {# A group is added to the map after its layers, so try again later. #}
            $(document).ready(function() {
                if (!{{ this._parent.get_name() }}.isPopupOpen()) {
                    {{ this._parent.get_name() }}.openPopup();
                }
            });
        {% endif %}

        {% if not lazy %}
        {% for name, element in this.script._children.items() %}
            {{element.render()}}
        {% endfor %}
        {% endif %}
    """)  # noqa

    header: Element
    html: Element
    script: Element

    show: bool
    lazy: bool
    options: dict[str, TypeJsonValueNoNone]

    def __init__(
        self,
        html: str | Element | None = None,
        parse_html: bool = False,
        max_width: str | int = "100%",
        show: bool = False,
        sticky: bool = False,
        lazy: bool = False,
        **kwargs: TypeJsonValue,
    ):
        super().__init__()
        self._name = "Popup"
        self.header = Element()
        self.html = Element()
        self.script = Element()

        self.header._parent = self
        self.html._parent = self
        self.script._parent = self

        script = not parse_html

        if isinstance(html, Element):
            self.html.add_child(html)
        elif html is not None:
            self.html.add_child(Html(str(html), script=script))

        self.show = show
        self.lazy = lazy
        default_options: dict[str, TypeJsonValue] = {
            "max_width": max_width,
            "autoClose": False if show or sticky else None,
            "closeOnClick": False if sticky else None,
        }
        self.options = remove_empty(**{**default_options, **kwargs})

    def render(self, **kwargs: Any) -> None:  # type: ignore[override]
        """Renders the HTML representation of the element."""
        for name, child in self._children.items():
            child.render(**kwargs)

        figure = self.get_root()
        assert isinstance(
            figure, Figure
        ), "You cannot render this Element if it is not in a Figure."

        figure.script.add_child(
            Element(self._template.render(this=self, kwargs=kwargs)),
            name=self.get_name(),
        )


class Tooltip(MacroElement):
    """
    Create a tooltip that shows text when hovering over its parent object.

    Parameters
    ----------
    text: str
        String to display as a tooltip on the object. If the argument is of a
        different type it will be converted to str.
    style: str, default None.
        HTML inline style properties like font and colors. Will be applied to
        a div with the text in it.
    sticky: bool, default True
        Whether the tooltip should follow the mouse.
    **kwargs
        These values will map directly to the Leaflet Options. More info
        available here: https://leafletjs.com/reference-1.9.4.html#tooltip

    """

    _template = Template("""
        {% macro script(this, kwargs) %}
            {{ this._parent.get_name() }}.bindTooltip(
                {# A double quote would end the style attribute. #}
                `<div{% if this.style %} style={{ this.style|replace('"', "&quot;")|tojson }}{% endif %}>
                     {{ this.text }}
                 </div>`,
                {{ this.options|tojavascript }}
            );
        {% endmacro %}
        """)

    text: str
    options: dict[str, TypeJsonValueNoNone]
    style: str  # only set if `style` is given and not `None` in `__init__`

    def __init__(
        self,
        text: str,
        style: str | None = None,
        sticky: bool = True,
        **kwargs: TypeJsonValue,
    ):
        super().__init__()
        self._name = "Tooltip"

        self.text = escape_backticks(str(text))

        kwargs.update({"sticky": sticky})
        self.options = remove_empty(**kwargs)

        if style:
            assert isinstance(
                style, str
            ), "Pass a valid inline HTML style property string to style."
            # noqa outside of type checking.
            self.style = style


class FitBounds(MacroElement):
    """Fit the map to contain a bounding box with the
    maximum zoom level possible.

    Parameters
    ----------
    bounds: list of (latitude, longitude) points
        Bounding box specified as two points [southwest, northeast]
        Empty bounds, as `get_bounds()` returns when there is no data, leave
        the view of the map as it is.
    padding_top_left: (x, y) point, default None
        Padding in the top left corner. Useful if some elements in
        the corner, such as controls, might obscure objects you're zooming
        to.
    padding_bottom_right: (x, y) point, default None
        Padding in the bottom right corner.
    padding: (x, y) point, default None
        Equivalent to setting both top left and bottom right padding to
        the same value.
    max_zoom: int, default None
        Maximum zoom to be used.
    """

    _template = Template("""
        {% macro script(this, kwargs) %}
            (function (map) {
                // Without any points, e.g. when the data on the map is empty,
                // there is nothing to fit. fitBounds would throw an error and
                // stop the script that draws the rest of the map.
                if (!L.latLngBounds({{ this.bounds|tojson }}).isValid()) {
                    return;
                }
                function fit() {
                    map.fitBounds(
                        {{ this.bounds|tojson }},
                        {{ this.options|tojson }}
                    );
                }
                fit();
                // A map that is hidden while it loads, like a notebook cell
                // outside the viewport or an inactive tab, has no size yet,
                // so fitBounds zooms all the way out. Fit again once the map
                // gets a size.
                var container = map.getContainer();
                if (
                    !(container.clientWidth && container.clientHeight)
                    && typeof ResizeObserver !== "undefined"
                ) {
                    var observer = new ResizeObserver(function () {
                        if (container.clientWidth && container.clientHeight) {
                            observer.disconnect();
                            map.invalidateSize();
                            fit();
                        }
                    });
                    observer.observe(container);
                }
            })({{ this._parent.get_name() }});
        {% endmacro %}
        """)

    bounds: TypeBounds
    options: dict[str, TypeJsonValueNoNone]

    def __init__(
        self,
        bounds: TypeBounds,
        padding_top_left: Sequence[float] | None = None,
        padding_bottom_right: Sequence[float] | None = None,
        padding: Sequence[float] | None = None,
        max_zoom: int | None = None,
    ):
        super().__init__()
        self._name = "FitBounds"
        self.bounds = bounds
        self.options = parse_options(
            max_zoom=max_zoom,
            padding_top_left=padding_top_left,
            padding_bottom_right=padding_bottom_right,
            padding=padding,
        )


class FitOverlays(MacroElement):
    """Fit the bounds of the maps to the enabled overlays.

    Parameters
    ----------
    padding: int, default 0
        Amount of padding in pixels applied in the corners.
    max_zoom: int, optional
        The maximum possible zoom to use when fitting to the bounds.
    fly: bool, default False
        Use a smoother, longer animation.
    fit_on_map_load: bool, default True
        Apply the fit when initially loading the map.
    """

    _template = Template("""
        {% macro script(this, kwargs) %}
        function {{ this.get_name() }}_customFlyToBounds() {
            let bounds = L.latLngBounds([]);
            function extendBounds(layer) {
                // A cluster knows its bounds, also of markers it doesn't show.
                const isCluster = L.MarkerClusterGroup
                    && layer instanceof L.MarkerClusterGroup;
                if (layer instanceof L.LayerGroup && !isCluster) {
                    // Not all groups have getBounds, and it throws an error if a
                    // layer in the group has no position, such as a HeatMap.
                    layer.eachLayer(extendBounds);
                } else if (typeof layer.getBounds === 'function') {
                    bounds.extend(layer.getBounds());
                } else if (typeof layer.getLatLng === 'function') {
                    bounds.extend(layer.getLatLng());
                }
            }
            {{ this._parent.get_name() }}.eachLayer(function(layer) {
                if (
                    layer instanceof L.LayerGroup
                    || typeof layer.getBounds === 'function'
                ) {
                    extendBounds(layer);
                }
            });
            if (bounds.isValid()) {
                {{ this._parent.get_name() }}.{{ this.method }}(bounds, {{ this.options|tojavascript }});
            }
        }
        {{ this._parent.get_name() }}.on('overlayadd', {{ this.get_name() }}_customFlyToBounds);
        {%- if this.fit_on_map_load %}
        {{ this.get_name() }}_customFlyToBounds();
        {%- endif %}
        {% endmacro %}
    """)

    method: Literal["flyToBounds", "fitBounds"]
    fit_on_map_load: bool
    options: dict[str, TypeJsonValueNoNone]

    def __init__(
        self,
        padding: int = 0,
        max_zoom: int | None = None,
        fly: bool = False,
        fit_on_map_load: bool = True,
    ):
        super().__init__()
        self._name = "FitOverlays"
        self.method = "flyToBounds" if fly else "fitBounds"
        self.fit_on_map_load = fit_on_map_load
        self.options = remove_empty(padding=(padding, padding), max_zoom=max_zoom)


class CustomPane(MacroElement):
    """
    Creates a custom pane to hold map elements.

    Behavior is as in https://leafletjs.com/examples/map-panes/

    Parameters
    ----------
    name: string
        Name of the custom pane. Other map elements can be added
        to the pane by specifying the 'pane' kwarg when constructing
        them.
    z_index: int or string, default 625
        The z-index that will be associated with the pane, and will
        determine which map elements lie over/under it. The default
        (625) corresponds to between markers and tooltips. Default
        panes and z-indexes can be found at
        https://leafletjs.com/reference-1.9.4.html#map-pane
    pointer_events: bool, default False
        Whether or not layers in the pane should interact with the
        cursor. Setting to False will prevent interfering with
        pointer events associated with lower layers.
    """

    _template = Template("""
        {% macro script(this, kwargs) %}
            var {{ this.get_name() }} = {{ this._parent.get_name() }}.createPane(
                {{ this.name|tojson }});
            {{ this.get_name() }}.style.zIndex = {{ this.z_index|tojson }};
            {% if not this.pointer_events %}
                {{ this.get_name() }}.style.pointerEvents = 'none';
            {% endif %}
        {% endmacro %}
        """)

    name: str
    z_index: int | str
    pointer_events: bool

    def __init__(
        self,
        name: str,
        z_index: int | str = 625,
        pointer_events: bool = False,
    ):
        super().__init__()
        self._name = "Pane"
        self.name = name
        self.z_index = z_index
        self.pointer_events = pointer_events
