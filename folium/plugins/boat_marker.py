from collections.abc import Sequence

from folium.elements import JSCSSMixin
from folium.features import DivIcon
from folium.map import Icon, Marker, Popup, Tooltip
from folium.template import Template
from folium.utilities import TypeJsonValue, remove_empty


class BoatMarker(JSCSSMixin, Marker):
    """Add a Marker in the shape of a boat.

    Parameters
    ----------
    location: tuple of length 2, default None
        The latitude and longitude of the marker.
        If None, then the middle of the map is used.
    heading: int, default 0
        Heading of the boat to an angle value between 0 and 360 degrees
    wind_heading: int, default None
        Heading of the wind to an angle value between 0 and 360 degrees
        If None, then no wind is represented.
    wind_speed: int, default 0
        Speed of the wind in knots.
    tooltip: str or folium.Tooltip, optional
        Text to display when hovering over the boat.

    https://github.com/thomasbrueggemann/leaflet.boatmarker

    """

    _template = Template("""
        {% macro script(this, kwargs) %}
            var {{ this.get_name() }} = L.boatMarker(
                {{ this.location|tojson }},
                {{ this.options|tojavascript }}
            ).addTo({{ this._parent.get_name() }});
            {% if this.wind_heading is not none -%}
            {{ this.get_name() }}.setHeadingWind(
                {{ this.heading }},
                {{ this.wind_speed }},
                {{ this.wind_heading }}
            );
            {% else -%}
            {{this.get_name()}}.setHeading({{this.heading}});
            {% endif -%}
        {% endmacro %}
        """)

    default_js = [
        (
            "boatmarkerjs",
            "https://cdn.jsdelivr.net/gh/thomasbrueggemann/leaflet.boatmarker@1193728f0626ae0cc55fbbd5912893446581332f/leaflet.boatmarker.min.js",
        ),
    ]

    heading: int
    wind_heading: int | None
    wind_speed: int

    def __init__(
        self,
        location: Sequence[float] | None,
        popup: Popup | str | None = None,
        icon: Icon | DivIcon | None = None,
        heading: int = 0,
        wind_heading: int | None = None,
        wind_speed: int = 0,
        tooltip: Tooltip | str | None = None,
        **kwargs: TypeJsonValue,
    ):
        super().__init__(location, popup=popup, icon=icon, tooltip=tooltip)
        self._name = "BoatMarker"
        self.heading = heading
        self.wind_heading = wind_heading
        self.wind_speed = wind_speed
        self.options = remove_empty(**kwargs)
