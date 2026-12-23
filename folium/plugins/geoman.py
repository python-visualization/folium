from typing import Any

from branca.element import MacroElement

from folium.elements import JSCSSMixin, leaflet_method
from folium.map import FeatureGroup
from folium.template import Template
from folium.utilities import JsCode, TypeJsonValue, TypePosition, remove_empty


class GeoMan(JSCSSMixin, MacroElement):
    """
    An Open Source Leaflet Plugin for editing polygons

    Examples
    --------
    >>> m = folium.Map()
    >>> Geoman().add_to(m)

    For more info please check
    https://github.com/geoman-io/leaflet-geoman/

    """

    _template = Template("""
        {% macro script(this, kwargs) %}
            /* ensure the name is usable */
            var {{this.get_name()}} = {{this._parent.get_name()}}.pm;
            {%- if this.feature_group  %}
                var drawnItems_{{ this.get_name() }} =
                    {{ this.feature_group.get_name() }};
            {%- else %}
                // FeatureGroup is to store editable layers.
                var drawnItems_{{ this.get_name() }} =
                    new L.featureGroup().addTo(
                        {{ this._parent.get_name() }}
                    );
            {%- endif %}

            /* The global variable below is needed to prevent streamlit-folium
               from barfing :-(
            */
            var drawnItems = drawnItems_{{ this.get_name() }};

            {{this.get_name()}}.addControls(
                {{this.options|tojavascript}}
            )

            drawnItems_{{ this.get_name() }}.eachLayer(function(layer){
                L.PM.reInitLayer(layer);
                {%- for event, handler in this.on.items()   %}
                layer.on(
                    "{{event}}",
                    {{handler}}
                );
                {%- endfor %}
            });

            var new_element_handler_{{ this.get_name() }} = function(e) {
                var layer = e.layer,
                    type = e.layerType;

                {%- for event, handler in this.on.items()   %}
                layer.on(
                    "{{event}}",
                    {{handler}}
                );
                {%- endfor %}
                drawnItems_{{ this.get_name() }}.addLayer(layer);
            };

            {{ this._parent.get_name() }}.on("pm:create", new_element_handler_{{ this.get_name() }});
            {{ this._parent.get_name() }}.on("pm:cut", new_element_handler_{{ this.get_name() }});

        {% endmacro %}
        """)

    default_js = [
        (
            "leaflet_geoman_js",
            "https://unpkg.com/@geoman-io/leaflet-geoman-free@2.20.8/dist/leaflet-geoman.js",
        )
    ]
    default_css = [
        (
            "leaflet_geoman_css",
            "https://unpkg.com/@geoman-io/leaflet-geoman-free@2.20.8/dist/leaflet-geoman.css",
        )
    ]

    feature_group: FeatureGroup | None
    on: dict[str, JsCode]
    options: dict[str, Any]

    def __init__(
        self,
        position: TypePosition = "topleft",
        feature_group: FeatureGroup | None = None,
        on: dict[str, JsCode] | None = None,
        **kwargs: TypeJsonValue,
    ):
        super().__init__()
        self._name = "GeoMan"
        self.feature_group = feature_group
        self.on = on or {}
        self.options = remove_empty(position=position, **kwargs)

    @leaflet_method
    def set_global_options(self, **kwargs: Any) -> None:
        pass

    @leaflet_method
    def enable_draw(self, shape: str, /, **kwargs: Any) -> None:
        pass

    @leaflet_method
    def disable_draw(self) -> None:
        pass

    @leaflet_method
    def set_path_options(
        self, *, options_modifier: dict[str, Any], **options: Any
    ) -> None:
        pass

    @leaflet_method
    def enable_global_edit_mode(self, **options: Any) -> None:
        pass

    @leaflet_method
    def disable_global_edit_mode(self) -> None:
        pass

    @leaflet_method
    def enable_global_drag_mode(self) -> None:
        pass

    @leaflet_method
    def disable_global_drag_mode(self) -> None:
        pass

    @leaflet_method
    def enable_global_removal_mode(self) -> None:
        pass

    @leaflet_method
    def disable_global_removal_mode(self) -> None:
        pass

    @leaflet_method
    def enable_global_cut_mode(self) -> None:
        pass

    @leaflet_method
    def disable_global_cut_mode(self) -> None:
        pass

    @leaflet_method
    def enable_global_rotation_mode(self) -> None:
        pass

    @leaflet_method
    def disable_global_rotation_mode(self) -> None:
        pass
