from branca.element import MacroElement

from folium.elements import JSCSSMixin
from folium.template import Template


class Terminator(JSCSSMixin, MacroElement):
    """
    Leaflet.Terminator is a simple plug-in to the Leaflet library to
    overlay day and night regions on maps.

    """

    _template = Template("""
        {% macro script(this, kwargs) %}
            var {{ this.get_name() }} = L.terminator().addTo({{this._parent.get_name()}});
            // The plugin doesn't move the regions itself. This sets the current time.
            setInterval(function() {
                {{ this.get_name() }}.setTime();
            }, 10000);
        {% endmacro %}
        """)

    default_js = [("terminator", "https://unpkg.com/@joergdietrich/leaflet.terminator")]

    def __init__(self):
        super().__init__()
        self._name = "Terminator"
