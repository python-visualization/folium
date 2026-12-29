from branca.element import MacroElement

from folium.template import Template


class FloatHtml(MacroElement):
    """Add a floating HTML panel over the map.

    Parameters
    ----------
    html : str
        HTML content to display in the panel.
    bottom : float, default 75
        Distance from the bottom as a percentage of the map height.
    left : float, default 75
        Distance from the left as a percentage of the map width.
    **kwargs
        CSS properties for the panel, such as `width="300px"`.
        Underscores in the names become hyphens, so `max_width="50%"` works too.

    Examples
    --------
    >>> import folium
    >>> from folium.plugins import FloatHtml
    >>> panel = FloatHtml("<b>Map notes</b>", bottom=5, left=5, width="200px")
    >>> panel.add_to(folium.Map())  # doctest: +ELLIPSIS
    <folium.plugins.float_html.FloatHtml object at ...>
    """

    _template = Template("""
        {% macro header(this,kwargs) %}
        <style>
            #{{ this.get_name() }} {
                position: absolute;
                z-index: 999999;
                bottom: {{ this.bottom }}%;
                left: {{ this.left }}%;
                {% for property, value in this.css.items() %}
                {{ property }}: {{ value }};
                {% endfor %}
            }
        </style>
        {% endmacro %}

        {% macro script(this,kwargs) %}
        var {{ this.get_name() }} = L.DomUtil.create("div");
        {{ this.get_name() }}.id = {{ this.get_name()|tojson }};
        {{ this.get_name() }}.innerHTML = {{ this.html|tojson }};
        {{ this._parent.get_name() }}.getContainer().appendChild({{ this.get_name() }});
        {% endmacro %}
    """)

    def __init__(
        self, html: str, bottom: float = 75, left: float = 75, **kwargs: str | float
    ):
        super().__init__()
        self._name = "FloatHtml"
        self.html = html
        self.bottom = bottom
        self.left = left
        self.css = {key.replace("_", "-"): value for key, value in kwargs.items()}
