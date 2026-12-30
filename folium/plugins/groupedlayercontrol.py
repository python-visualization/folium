from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from branca.element import MacroElement

from folium.elements import JSCSSMixin
from folium.map import Layer
from folium.template import Template
from folium.utilities import TypeJsonValue, remove_empty


class GroupedLayerControl(JSCSSMixin, MacroElement):
    """
    Create a Layer Control with groups of overlays.

    Parameters
    ----------
    groups : dict
        A dictionary where the keys are group names and the values are lists
        of layer objects. For example::

            {
                "Group 1": [layer1, layer2],
                "Group 2": [layer3, layer4]
            }

    exclusive_groups : bool, default True
        Whether to use radio buttons (default) or checkboxes.
        If you want to use both, use two separate instances of this class.
    base_layers : list, default None
        Layer objects, typically tile layers, to show as base layers in this
        control. These are removed from the regular LayerControl. Use the
        layers' `show` argument to choose which one is shown on opening.
    group_checkboxes : bool, default False
        Show a checkbox next to each non-exclusive group label to toggle all
        layers in that group. Use with `exclusive_groups=False`.
    draggable : bool, default False
        By default the control has a fixed position. Set this argument to True
        to allow dragging the control around.
    **kwargs
        Additional (possibly inherited) options. See
        https://leafletjs.com/reference-1.9.4.html#control-layers
    """

    default_js = [
        (
            "leaflet.groupedlayercontrol.min.js",
            "https://cdnjs.cloudflare.com/ajax/libs/leaflet-groupedlayercontrol/0.6.1/leaflet.groupedlayercontrol.min.js",  # noqa
        ),
    ]
    default_css = [
        (
            "leaflet.groupedlayercontrol.min.css",
            "https://cdnjs.cloudflare.com/ajax/libs/leaflet-groupedlayercontrol/0.6.1/leaflet.groupedlayercontrol.min.css",  # noqa
        )
    ]

    _template = Template("""
        {% macro script(this,kwargs) %}

            var {{ this.get_name() }} = L.control.groupedLayers(
                {%- if this.base_layers %}
                {
                    {%- for key, val in this.base_layers.items() %}
                    {{ key|tojson }} : {{ val.get_name() }},
                    {%- endfor %}
                },
                {%- else %}
                null,
                {%- endif %}
                {
                    {%- for group_name, overlays in this.grouped_overlays.items() %}
                    {{ group_name|tojson }} : {
                        {%- for overlaykey, val in overlays.items() %}
                        {{ overlaykey|tojson }} : {{ val.get_name() }},
                        {%- endfor %}
                    },
                    {%- endfor %}
                },
                {{ this.options|tojavascript }},
            ).addTo({{this._parent.get_name()}});

            {%- for val in this.layers_untoggle %}
            {{ val.get_name() }}.remove();
            {%- endfor %}

            {%- if this.draggable %}
            new L.Draggable({{ this.get_name() }}.getContainer()).enable();
            {%- endif %}

        {% endmacro %}
        """)

    options: dict[str, Any]
    draggable: bool
    base_layers: dict[str, Layer]
    layers_untoggle: list[Layer]
    grouped_overlays: dict[str, dict[str, Layer]]

    def __init__(
        self,
        groups: Mapping[str, Sequence[Layer]],
        exclusive_groups: bool = True,
        base_layers: Iterable[Layer] | None = None,
        group_checkboxes: bool = False,
        draggable: bool = False,
        **kwargs: TypeJsonValue,
    ):
        super().__init__()
        self._name = "GroupedLayerControl"
        self.options = remove_empty(**kwargs)
        self.draggable = draggable
        if exclusive_groups:
            self.options["exclusiveGroups"] = list(groups.keys())
        if group_checkboxes:
            self.options["groupCheckboxes"] = group_checkboxes
        self.base_layers = {}
        for element in base_layers or []:
            self.base_layers[element.layer_name] = element
            element.control = False
        self.layers_untoggle = []
        self.grouped_overlays = {}
        for group_name, sublist in groups.items():
            self.grouped_overlays[group_name] = {}
            for element in sublist:
                self.grouped_overlays[group_name][element.layer_name] = element
                if not element.show:
                    self.layers_untoggle.append(element)
                # make sure the elements used in GroupedLayerControl
                # don't show up in the regular LayerControl.
                element.control = False
            if exclusive_groups:
                # only enable the radio button of the first layer that should be shown
                shown = [element for element in sublist if element.show]
                for element in shown[1:]:
                    self.layers_untoggle.append(element)
