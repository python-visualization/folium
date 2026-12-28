from branca.element import MacroElement

from folium.template import Template


class FloatImage(MacroElement):
    """Adds a floating image in HTML canvas on top of the map.

    Parameters
    ----------
    image: str
        Url to image location. Can also be an inline image using a data URI
        or a local file using `file://`.
    bottom: int, default 75
        Vertical position from the bottom, as a percentage of screen height.
    left: int, default 75
        Horizontal position from the left, as a percentage of screen width.
    **kwargs
        Additional keyword arguments are applied as CSS properties.
        Underscores in the names become hyphens.
        For example: `width='300px'`, `max_width='50%'`.

    """

    _template = Template("""
            {% macro header(this,kwargs) %}
                <style>
                    #{{this.get_name()}} {
                        position: absolute;
                        bottom: {{this.bottom}}%;
                        left: {{this.left}}%;
                        {%- for property, value in this.css.items() %}
                          {{ property }}: {{ value }};
                        {%- endfor %}
                        }
                </style>
            {% endmacro %}

            {% macro html(this,kwargs) %}
            <img id="{{this.get_name()}}" alt="float_image"
                 src="{{ this.image|e }}"
                 style="z-index: 999999">
            </img>
            {% endmacro %}
            """)

    image: str
    bottom: int
    left: int
    css: dict[str, str | float]

    def __init__(
        self, image: str, bottom: int = 75, left: int = 75, **kwargs: str | float
    ):
        super().__init__()
        self._name = "FloatImage"
        self.image = image
        self.bottom = bottom
        self.left = left
        self.css = {key.replace("_", "-"): value for key, value in kwargs.items()}
