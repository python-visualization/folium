"""
Test FloatImage
---------------
"""

import folium
from folium import plugins
from folium.template import Template
from folium.utilities import normalize


def test_float_image():
    m = folium.Map([45.0, 3.0], zoom_start=4)
    url = "https://raw.githubusercontent.com/SECOORA/static_assets/master/maps/img/rose.png"
    szt = plugins.FloatImage(url, bottom=60, left=70, width="20%")
    m.add_child(szt)
    m._repr_html_()

    out = normalize(m._parent.render())

    # Verify that the div has been created.
    tmpl = Template("""
        <img id="{{this.get_name()}}" alt="float_image"
        src="https://raw.githubusercontent.com/SECOORA/static_assets/master/maps/img/rose.png"
        style="z-index: 999999">
        </img>
    """)
    assert normalize(tmpl.render(this=szt)) in out

    # Verify that the style has been created.
    tmpl = Template("""
        <style>
            #{{this.get_name()}} {
                position: absolute;
                bottom: 60%;
                left: 70%;
                width: 20%;
                }
        </style>
    """)
    assert normalize(tmpl.render(this=szt)) in out

    bounds = m.get_bounds()
    assert bounds == [[None, None], [None, None]], bounds


def test_float_image_escapes_src():
    m = folium.Map()
    image = 'https://example.com/a.png?x=1&y="2"'
    plugins.FloatImage(image).add_to(m)
    out = m.get_root().render()
    assert 'src="https://example.com/a.png?x=1&amp;y=&#34;2&#34;"' in out
    assert 'y="2"' not in out


def test_float_image_css_property_names():
    m = folium.Map()
    kwargs = {"max_width": "50%", "border-radius": "8px"}
    image = plugins.FloatImage("https://example.com/a.png", **kwargs).add_to(m)
    out = normalize(m.get_root().render())
    tmpl = Template("""
        <style>
            #{{this.get_name()}} {
                position: absolute;
                bottom: 75%;
                left: 75%;
                max-width: 50%;
                border-radius: 8px;
                }
        </style>
    """)
    assert normalize(tmpl.render(this=image)) in out
