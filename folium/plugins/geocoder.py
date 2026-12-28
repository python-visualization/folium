from typing import Any

from branca.element import MacroElement

from folium.elements import JSCSSMixin
from folium.template import Template, _to_escaped_json
from folium.utilities import (
    JsCode,
    TypeJsonValue,
    TypePosition,
    camelize,
    remove_empty,
)


class Geocoder(JSCSSMixin, MacroElement):
    """A simple geocoder for Leaflet that by default uses OSM/Nominatim.

    Please respect the Nominatim usage policy:
    https://operations.osmfoundation.org/policies/nominatim/

    Parameters
    ----------
    collapsed: bool, default False
        If True, collapses the search box unless hovered/clicked.
    position: str, default 'topright'
        Choose from 'topleft', 'topright', 'bottomleft' or 'bottomright'.
    add_marker: bool, default True
        If True, adds a marker on the found location.
    zoom: int, default 11, optional
        Set zoom level used for displaying the geocode result, note that this only has an effect when add_marker is set to False. Set this to None to preserve the current map zoom level.
    provider: str, default 'nominatim'
        Defaults to "nominatim", see https://github.com/perliedman/leaflet-control-geocoder/tree/2.4.0/src/geocoders for other built-in providers.
    provider_options: dict, default {}
        For use with specific providers that may require api keys or other parameters.
        The names inside `geocodingQueryParams` and `reverseQueryParams` are sent to
        the provider as they are, e.g. `{"geocodingQueryParams": {"exclude_place_ids": "123"}}`.

    For all options see https://github.com/perliedman/leaflet-control-geocoder

    """

    _template = Template("""
        {% macro script(this, kwargs) %}

            var geocoderOpts_{{ this.get_name() }} = {{ this._js_options|tojavascript }};

            // note: geocoder name should start with lowercase
            var geocoderName_{{ this.get_name() }} = geocoderOpts_{{ this.get_name() }}["provider"];

            var customGeocoder_{{ this.get_name() }} = L.Control.Geocoder[ geocoderName_{{ this.get_name() }} ](
                geocoderOpts_{{ this.get_name() }}['providerOptions']
            );
            geocoderOpts_{{ this.get_name() }}["geocoder"] = customGeocoder_{{ this.get_name() }};

            L.Control.geocoder(
                geocoderOpts_{{ this.get_name() }}
            ).on('markgeocode', function(e) {
                var zoom = geocoderOpts_{{ this.get_name() }}['zoom'] != null
                    ? geocoderOpts_{{ this.get_name() }}['zoom']
                    : {{ this._parent.get_name() }}.getZoom();
                {{ this._parent.get_name() }}.setView(e.geocode.center, zoom);
            }).addTo({{ this._parent.get_name() }});

        {% endmacro %}
    """)

    default_js = [
        (
            "Control.Geocoder.js",
            "https://unpkg.com/leaflet-control-geocoder@42.0.0/dist/Control.Geocoder.js",
        )
    ]
    default_css = [
        (
            "Control.Geocoder.css",
            "https://unpkg.com/leaflet-control-geocoder@42.0.0/dist/Control.Geocoder.css",
        )
    ]

    options: dict[str, Any]

    def __init__(
        self,
        collapsed: bool = False,
        position: TypePosition = "topright",
        add_marker: bool = True,
        zoom: int | None = 11,
        provider: str = "nominatim",
        provider_options: dict[str, Any] = {},
        **kwargs: TypeJsonValue,
    ):
        super().__init__()
        self._name = "Geocoder"
        self.options = remove_empty(
            collapsed=collapsed,
            position=position,
            default_mark_geocode=add_marker,
            zoom=zoom,
            provider=provider,
            provider_options=provider_options,
            **kwargs,
        )

    @property
    def _js_options(self) -> dict[str, Any]:
        """Return the options with names meant for the provider kept as they are.

        The `tojavascript` filter only camelizes string keys, so pass the names
        that should not change as Javascript code.
        """
        provider_options = self.options.get("provider_options")
        if not isinstance(provider_options, dict):
            return self.options

        js_provider_options: dict[Any, Any] = {}
        for key, value in provider_options.items():
            if key in ("app_id", "app_code"):
                # The HERE geocoder has these options in snake case.
                key = _verbatim(key)
            elif isinstance(value, dict) and camelize(str(key)) in (
                "geocodingQueryParams",
                "reverseQueryParams",
            ):
                value = {_verbatim(name): param for name, param in value.items()}
            js_provider_options[key] = value
        return {**self.options, "provider_options": js_provider_options}


def _verbatim(key: Any) -> Any:
    return JsCode(_to_escaped_json(key)) if isinstance(key, str) else key
