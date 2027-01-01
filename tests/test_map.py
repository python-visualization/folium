"""
Folium map Tests
----------------

"""

import re
import warnings

import numpy as np
import pytest
from branca.colormap import LinearColormap
from branca.element import Element, Figure

import folium
from folium import GeoJson, Map, TileLayer, VegaLite
from folium.map import Class, CustomPane, Icon, LayerControl, Marker, Popup, Tooltip
from folium.utilities import JsCode, normalize

tmpl = """
        <div id="{id}"
                style="width: {width}; height: {height};">
                {text}</div>
""".format


@pytest.mark.parametrize("overlay", [True, False])
def test_layer_control_duplicate_names(overlay):
    m = Map(tiles=None)
    folium.FeatureGroup(name="Stores", overlay=overlay).add_to(m)
    last = folium.FeatureGroup(name="Stores", overlay=overlay).add_to(m)
    control = LayerControl().add_to(m)

    with pytest.warns(UserWarning, match="Duplicate layer name 'Stores'"):
        m.get_root().render()
    layers = control.overlays if overlay else control.base_layers
    assert layers["Stores"] == last.get_name()


def test_layer_control_names_are_separate_for_base_layers_and_overlays():
    m = Map(tiles=None)
    folium.FeatureGroup(name="Stores", overlay=False).add_to(m)
    folium.FeatureGroup(name="Stores").add_to(m)
    folium.FeatureGroup(name="Stores", control=False).add_to(m)
    LayerControl().add_to(m)

    with warnings.catch_warnings():
        warnings.simplefilter("error", UserWarning)
        m.get_root().render()


@pytest.mark.parametrize(
    "group_type, factory",
    [(folium.LayerGroup, "layerGroup"), (folium.FeatureGroup, "featureGroup")],
)
def test_group_options(group_type, factory):
    m = Map(tiles=None)
    group_type(custom_option="roads").add_to(m)

    # Leaflet takes an array of layers first and the options second.
    out = normalize(m.get_root().render())
    assert f'L.{factory}([],{{"customOption": "roads",}})' in out


def test_layer_control_initialization():
    layer_control = LayerControl()
    assert layer_control._name == "LayerControl"
    assert layer_control.options["position"] == "topright"
    assert layer_control.options["collapsed"] is True
    assert layer_control.options["autoZIndex"] is True
    assert layer_control.draggable is False
    assert layer_control.base_layers == {}
    assert layer_control.overlays == {}


def test_layer_control_reset():
    layer_control = LayerControl()
    layer_control.base_layers = {"Layer1": "layer1"}
    layer_control.overlays = {"Layer2": "layer2"}
    layer_control.reset()
    assert layer_control.base_layers == {}
    assert layer_control.overlays == {}


def test_layer_control_render():
    m = Map(tiles=None)
    layer1 = TileLayer().add_to(m)
    layer2 = Marker([0, 0]).add_to(m)
    layer3 = GeoJson({}).add_to(m)
    layer1.control = True
    layer2.control = False
    layer3.control = True
    layer1.layer_name = "Layer1"
    layer2.layer_name = "Layer2"
    layer3.layer_name = "Layer3"
    layer1.get_name = lambda: "layer1"
    layer2.get_name = lambda: "layer2"
    layer3.get_name = lambda: "layer3"

    layer_control = LayerControl().add_to(m)
    layer_control.render()

    assert layer_control.base_layers == {"Layer1": "layer1"}
    assert layer_control.overlays == {"Layer3": "layer3"}


def test_layer_visibility_on_repeated_render():
    m = Map(tiles=None)
    layer = folium.FeatureGroup(name="Cycling").add_to(m)
    control = LayerControl().add_to(m)
    add_layer = f"{layer.get_name()}.addTo({m.get_name()});"

    for show in (True, False, False, True):
        layer.show = show
        rendered = m.get_root().render()
        assert rendered.count(add_layer) == int(show)
        assert control.overlays == {"Cycling": layer.get_name()}


def test_layer_control_draggable():
    m = Map(tiles=None)
    layer_control = LayerControl(draggable=True).add_to(m)
    expected = f"new L.Draggable({ layer_control.get_name() }.getContainer()).enable();"
    rendered = m.get_root().render()
    assert normalize(expected) in normalize(rendered)


def test_popup_ascii():
    popup = Popup("Some text.")
    _id = list(popup.html._children.keys())[0]
    kw = {
        "id": _id,
        "width": "100.0%",
        "height": "100.0%",
        "text": "Some text.",
    }
    assert "".join(popup.html.render().split()) == "".join(tmpl(**kw).split())


def test_popup_quotes():
    popup = Popup("Let's try quotes", parse_html=True)
    _id = list(popup.html._children.keys())[0]
    kw = {
        "id": _id,
        "width": "100.0%",
        "height": "100.0%",
        "text": "Let&#39;s try quotes",
    }
    assert "".join(popup.html.render().split()) == "".join(tmpl(**kw).split())


def test_popup_unicode():
    popup = Popup("Ça c'est chouette", parse_html=True)
    _id = list(popup.html._children.keys())[0]
    kw = {
        "id": _id,
        "width": "100.0%",
        "height": "100.0%",
        "text": "Ça c&#39;est chouette",
    }
    assert "".join(popup.html.render().split()) == "".join(tmpl(**kw).split())


@pytest.mark.parametrize("lazy", [False, True])
def test_popup_multiple_children(lazy):
    popup = Popup("First", lazy=lazy)
    popup.html.add_child(Popup("Second").html)
    marker = Marker([0, 0], popup=popup).add_to(Map(tiles=None))
    rendered = popup._template.render(this=popup, kwargs={})

    # Setting content once per child discards all but the last child.
    assert rendered.count(".setContent(") == 1
    assert "First" in rendered
    assert "Second" in rendered
    for name in popup.html._children:
        assert f"{popup.get_name()}_content.appendChild({name});" in rendered
    if lazy:
        assert rendered.count(".once('popupopen'") == 1
    assert f"{marker.get_name()}.bindPopup({popup.get_name()})" in rendered


@pytest.mark.parametrize("lazy", [False, True])
def test_popup_chart(lazy):
    """The script of a chart has to run where the div of the chart is defined."""
    popup = Popup(lazy=lazy)
    chart = VegaLite({"mark": "bar"}).add_to(popup)
    marker = Marker([0, 0], popup=popup).add_to(Map(tiles=None))
    marker.get_root().render()
    rendered = normalize(popup._template.render(this=popup, kwargs={}))

    if lazy:
        start = f"{marker.get_name()}.once('popupopen',function() {{"
        before, rest = rendered.split(start)
        content, after = rest.split("});" + f"{marker.get_name()}.bindPopup(")
        assert chart.get_name() not in before + after
    else:
        assert ".once(" not in rendered
        content = rendered
    div = content.index(f"var {chart.get_name()} = $(")
    script = content.index(f"vegaEmbed({chart.get_name()},")
    assert div < script
    assert content.count("vegaEmbed(") == 1


def test_popup_sticky():
    m = Map()
    popup = Popup("Some text.", sticky=True).add_to(m)
    rendered = popup._template.render(this=popup, kwargs={})
    expected = """
    var {popup_name} = L.popup({{
        "maxWidth": "100%",
        "autoClose": false,
        "closeOnClick": false,
    }});

    var {html_name} = $(`<div id="{html_name}" style="width: 100.0%; height: 100.0%;">Some text.</div>`)[0];
    {popup_name}.setContent({html_name});
    {map_name}.bindPopup({popup_name});
    """.format(
        popup_name=popup.get_name(),
        html_name=list(popup.html._children.keys())[0],
        map_name=m.get_name(),
    )
    assert normalize(rendered) == normalize(expected)


def test_popup_show():
    m = Map()
    popup = Popup("Some text.", show=True).add_to(m)
    rendered = popup._template.render(this=popup, kwargs={})
    expected = """
    var {popup_name} = L.popup({{
        "maxWidth": "100%","autoClose": false,
    }});
    var {html_name} = $(`<div id="{html_name}" style="width: 100.0%; height: 100.0%;">Some text.</div>`)[0];
    {popup_name}.setContent({html_name});
    {map_name}.bindPopup({popup_name}).openPopup();
    $(document).ready(function() {{
        if (!{map_name}.isPopupOpen()) {{
            {map_name}.openPopup();
        }}
    }});
    """.format(
        popup_name=popup.get_name(),
        html_name=list(popup.html._children.keys())[0],
        map_name=m.get_name(),
    )
    # assert compare_rendered(rendered, expected)
    assert normalize(rendered) == normalize(expected)


def test_popup_lower_camel_case_options():
    """The names of Leaflet are accepted, also for options that Popup sets itself."""
    popup = Popup("Some text.", autoClose=False, closeOnClick=False)
    assert popup.options["autoClose"] is False
    assert popup.options["closeOnClick"] is False
    # They take precedence over the values that follow from `show` and `sticky`.
    popup = Popup("Some text.", sticky=True, autoClose=True)
    assert popup.options["autoClose"] is True
    assert popup.options["closeOnClick"] is False


def test_include():
    create_tile = """
        function(coords, done) {
            const url = this.getTileUrl(coords);
            const img = document.createElement('img');
            fetch(url, {
              headers: {
                "Authorization": "Bearer <Token>"
              },
            })
            .then((response) => {
                img.src = URL.createObjectURL(response.body);
                done(null, img);
            })
            return img;
        }
    """
    TileLayer.include(create_tile=JsCode(create_tile))
    tiles = TileLayer(
        tiles="OpenStreetMap",
    )
    m = Map(
        tiles=tiles,
    )
    rendered = m.get_root().render()
    Class._includes.clear()
    expected = """
    L.TileLayer.include({
      "createTile":
        function(coords, done) {
            const url = this.getTileUrl(coords);
            const img = document.createElement('img');
            fetch(url, {
              headers: {
                "Authorization": "Bearer <Token>"
              },
            })
            .then((response) => {
                img.src = URL.createObjectURL(response.body);
                done(null, img);
            })
            return img;
        },
    })
    """
    assert normalize(expected) in normalize(rendered)


def test_include_once():
    abc = "MY BEAUTIFUL SENTINEL"
    TileLayer.include(abc=abc)
    tiles = TileLayer(
        tiles="OpenStreetMap",
    )
    m = Map(
        tiles=tiles,
    )
    TileLayer(
        tiles="OpenStreetMap",
    ).add_to(m)

    rendered = m.get_root().render()
    Class._includes.clear()

    assert rendered.count(abc) == 1, "Includes should happen only once per class"


def _assert_included_before(html, layer):
    include = "L.TileLayer.include("
    assert html.count(include) == 1
    assert html.index(include) < html.index(f"var {layer.get_name()} =")


def test_include_before_first_layer():
    m = Map(tiles=None)
    first = TileLayer("OpenStreetMap").add_to(m)
    Marker([0, 0]).add_to(m)
    TileLayer("OpenStreetMap").add_to(m)
    TileLayer.include(abc="MY BEAUTIFUL SENTINEL")
    # Render twice, like showing a map in a notebook and then saving it.
    rendered = [m.get_root().render() for _ in range(2)]
    Class._includes.clear()

    for html in rendered:
        _assert_included_before(html, first)


def test_include_after_first_render():
    m = Map(tiles=None)
    first = TileLayer("OpenStreetMap").add_to(m)
    Marker([0, 0]).add_to(m)
    m.get_root().render()
    TileLayer.include(abc="MY BEAUTIFUL SENTINEL")
    rendered = m.get_root().render()
    Class._includes.clear()

    _assert_included_before(rendered, first)


def test_include_after_own_script():
    m = Map(tiles=None)
    TileLayer("OpenStreetMap").add_to(m)
    m.get_root().script.add_child(Element("const my_function = () => {};"))
    TileLayer.include(abc=JsCode("my_function"))
    rendered = m.get_root().render()
    Class._includes.clear()

    assert rendered.index("const my_function") < rendered.index("L.TileLayer.include(")


@pytest.mark.parametrize(
    "layer, leaflet_class",
    [
        (GeoJson({"type": "Point", "coordinates": [0, 0]}), "L.GeoJSON"),
        (folium.WmsTileLayer("https://example.com/wms", "a"), "L.TileLayer.WMS"),
    ],
    ids=["GeoJson", "WmsTileLayer"],
)
def test_include_with_other_leaflet_name(layer, leaflet_class):
    m = Map(tiles=None)
    layer.add_to(m)
    type(layer).include(abc="MY BEAUTIFUL SENTINEL")
    rendered = m.get_root().render()
    Class._includes.clear()
    assert f"{leaflet_class}.include(" in rendered


@pytest.mark.parametrize("value", [0, 2.5])
def test_popup_number(value):
    popup = Popup(value)
    Marker([0, 0], popup=popup).add_to(Map())
    rendered = popup._template.render(this=popup, kwargs={})
    assert f">{value}</div>" in rendered


def test_popup_backticks():
    m = Map()
    popup = Popup("back`tick`tick").add_to(m)
    rendered = popup._template.render(this=popup, kwargs={})
    expected = """
    var {popup_name} = L.popup({{
        "maxWidth": "100%",
    }});
    var {html_name} = $(`<div id="{html_name}" style="width: 100.0%; height: 100.0%;">back\\`tick\\`tick</div>`)[0];
    {popup_name}.setContent({html_name});
    {map_name}.bindPopup({popup_name});
    """.format(
        popup_name=popup.get_name(),
        html_name=list(popup.html._children.keys())[0],
        map_name=m.get_name(),
    )
    assert normalize(rendered) == normalize(expected)


@pytest.mark.parametrize("lazy", [False, True])
def test_popup_keeps_newlines(lazy):
    text = "<pre>name  area\nParis  105\nLyon    48</pre>"
    popup = Popup(text, lazy=lazy)
    Marker([0, 0], popup=popup).add_to(Map())
    # Don't normalize the result, since that removes the newlines.
    assert text in popup._template.render(this=popup, kwargs={})


@pytest.mark.parametrize("element", [folium.Html, folium.Element])
def test_popup_escapes_elements(element):
    text = r"Hawai`i ${5} C:\users"
    html = element(text, script=True) if element is folium.Html else element(text)
    popup = Popup(html).add_to(Map())
    rendered = popup._template.render(this=popup, kwargs={})
    assert r"Hawai\`i \${5} C:\\users" in rendered
    # Only the script of the popup is escaped, not the element.
    assert text in html.render()


@pytest.mark.parametrize("cls", [Popup, Tooltip])
def test_popup_and_tooltip_with_script_element(cls):
    # The browser would end the script of the map at the first `</script>`.
    m = Map()
    cls("<script>let a = 1;</script>").add_to(Marker([0, 0]).add_to(m))
    rendered = m.get_root().render()
    assert r"<script>let a = 1;<\/script>" in rendered
    assert "let a = 1;</script>" not in rendered


def test_popup_backslashes():
    m = Map()
    # A backslash followed by a digit would become an illegal octal escape
    # sequence inside the JS template literal if it is not escaped, see #1907.
    popup = Popup("C:\\path\\20190221").add_to(m)
    rendered = popup._template.render(this=popup, kwargs={})
    expected = r"""
    var {popup_name} = L.popup({{
        "maxWidth": "100%",
    }});
    var {html_name} = $(`<div id="{html_name}" style="width: 100.0%; height: 100.0%;">C:\\path\\20190221</div>`)[0];
    {popup_name}.setContent({html_name});
    {map_name}.bindPopup({popup_name});
    """.format(
        popup_name=popup.get_name(),
        html_name=list(popup.html._children.keys())[0],
        map_name=m.get_name(),
    )
    assert normalize(rendered) == normalize(expected)


@pytest.mark.parametrize("parse_html", [False, True])
def test_popup_template_literal_interpolation(parse_html):
    m = Map()
    popup = Popup("price: ${price}", parse_html=parse_html).add_to(m)
    rendered = popup._template.render(this=popup, kwargs={})
    assert "price: \\${price}" in rendered
    assert "price: ${price}" not in rendered


def test_tooltip_template_literal_interpolation():
    m = Map()
    marker = Marker([0, 0]).add_to(m)
    tooltip = Tooltip("price: ${price}").add_to(marker)
    rendered = tooltip._template.module.script(this=tooltip, kwargs={})
    assert "price: \\${price}" in rendered
    assert "price: ${price}" not in rendered


def test_tooltip_backslashes_and_backticks():
    m = Map()
    marker = Marker([0, 0]).add_to(m)
    tooltip = Tooltip("C:\\path\\20190221 `tick`").add_to(marker)
    rendered = tooltip._template.module.script(this=tooltip, kwargs={})
    expected = rf"""
    {marker.get_name()}.bindTooltip(
        `<div>
             C:\\path\\20190221 \`tick\`
         </div>`,
        {{
          "sticky": true,
        }}
    );
    """
    assert normalize(rendered) == normalize(expected)


@pytest.mark.parametrize(
    "style, expected",
    [
        (
            'font-family: "Courier New"; color: red',
            r"font-family: \u0026quot;Courier New\u0026quot;; color: red",
        ),
        (
            "font-family: 'Courier New'; color: red",
            r"font-family: \u0027Courier New\u0027; color: red",
        ),
        (
            "font-family: &quot;Courier New&quot;; color: red",
            r"font-family: \u0026quot;Courier New\u0026quot;; color: red",
        ),
    ],
)
def test_tooltip_style_with_quotes(style, expected):
    m = Map()
    marker = Marker([0, 0]).add_to(m)
    tooltip = Tooltip("text", style=style).add_to(marker)
    rendered = tooltip._template.module.script(this=tooltip, kwargs={})
    assert f'<div style="{expected}">' in rendered


def test_icon_valid_marker_colors():
    assert len(Icon.color_options) == 19
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        for color in Icon.color_options:
            Icon(color=color)


def test_custom_pane_show():
    m = Map()
    pane = CustomPane("test-name", z_index=625, pointer_events=False).add_to(m)
    rendered = pane._template.module.script(this=pane, kwargs={})
    expected = f"""
    var {pane.get_name()} = {m.get_name()}.createPane("test-name");
    {pane.get_name()}.style.zIndex = 625;
    {pane.get_name()}.style.pointerEvents = 'none';
    """
    assert normalize(rendered) == normalize(expected)


def test_marker_valid_location():
    m = Map()
    marker = Marker()
    marker.add_to(m)
    with pytest.raises(ValueError):
        m.render()


def test_marker_numpy_array_as_location():
    Marker(np.array([0, 0]))


def test_set_icon_clears_size_of_previous_icon():
    # Leaflet reuses the <img> of the default icon, so its inline size must be
    # cleared for a custom icon without icon_size to keep its natural size.
    from folium.features import CustomIcon

    m = Map()
    marker = Marker([0, 0], icon=CustomIcon("https://example.com/logo.png"))
    marker.add_to(m)
    script = normalize(m.get_root().render())
    element = f"{marker.get_name()}.getElement()"
    set_icon = f"{marker.get_name()}.setIcon({marker.icon.get_name()});"
    assert element in script
    assert set_icon in script
    assert script.index(element) < script.index(set_icon)
    for prop in ("width", "height", "marginLeft", "marginTop"):
        assert f'.style.{prop} = "";' in script


def test_replace_marker_icon_after_render():
    m = Map(tiles=None)
    marker = Marker([0, 0], icon=folium.DivIcon(html="Old")).add_to(m)
    m.get_root().render()

    icon = folium.DivIcon(html="New")
    marker.set_icon(icon)
    out = m.get_root().render()
    call = f"{marker.get_name()}.setIcon({icon.get_name()});"
    assert out.index(f"var {icon.get_name()} =") < out.index(call)
    assert out.count(f"{marker.get_name()}.setIcon(") == 1
    assert m.get_root().render() == out


def test_icon_hex_marker_color():
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        icon = Icon(color="#00A6A6")
    assert icon.options["marker_color"] == "00A6A6"
    header = normalize(icon._template.module.header(this=icon, kwargs={}))
    # The pin is drawn on a pseudo-element: Leaflet's inline transform on the
    # marker element would override a rotation set on the element itself.
    assert ".awesome-marker-icon-00A6A6::before {" in header
    assert "background-color: #00A6A6;" in header


@pytest.mark.parametrize(
    "angle, expected",
    [
        (0, 0),
        (45, 45),
        # as computed or read with numpy and pandas
        (45.0, 45),
        (np.float64(30.6), 31),
        (359.7, 0),
        # as returned by atan2
        (-45, 315),
        (-0.2, 0),
        (405, 45),
        # a missing direction
        (None, 0),
        (np.nan, 0),
    ],
)
def test_icon_angle(angle, expected):
    icon = Icon(angle=angle)
    # leaflet.awesome.rotate.css has classes for whole degrees up to 360
    assert icon.options["extra_classes"] == f"fa-rotate-{expected}"


@pytest.mark.filterwarnings("ignore::UserWarning")
def test_icon_invalid_marker_colors():
    pytest.warns(UserWarning, Icon, color="lila")
    pytest.warns(UserWarning, Icon, color=42)
    pytest.warns(UserWarning, Icon, color=None)


def test_repeated_save_produces_identical_html(tmp_path):
    """Regression test for https://github.com/python-visualization/folium/issues/2237"""
    m = Map(location=[40.75, -73.98], zoom_start=13)
    locations = [
        [40.7829, -73.9654],
        [40.7484, -73.9857],
        [40.7580, -73.9855],
    ]
    for lat, lon in locations:
        Marker([lat, lon], icon=Icon(color="blue", icon="info-sign")).add_to(m)

    path1 = tmp_path / "1.html"
    path2 = tmp_path / "2.html"
    path3 = tmp_path / "3.html"
    m.save(path1)
    m.save(path2)
    m.save(path3)

    html1 = path1.read_text()
    html2 = path2.read_text()
    html3 = path3.read_text()
    assert html1 == html2 == html3


@pytest.mark.parametrize(
    "add_element, expected",
    [
        (
            lambda m: folium.CircleMarker([45, 3], radius=np.int64(5)).add_to(m),
            '"radius": 5',
        ),
        (
            lambda m: folium.TileLayer(max_zoom=np.int64(18)).add_to(m),
            '"maxZoom": 18',
        ),
        (
            lambda m: folium.Marker(
                [45, 3], popup=folium.Popup("x", max_width=np.int64(300))
            ).add_to(m),
            '"maxWidth": 300,',
        ),
        (
            lambda m: folium.Marker(
                [45, 3], icon=folium.DivIcon(icon_size=np.array([20, 20]))
            ).add_to(m),
            '"iconSize": [20,20]',
        ),
        (
            lambda m: m.fit_bounds(np.array([[45.0, 3.0], [46.0, 4.0]])),
            "fitBounds([[45.0,3.0],[46.0,4.0]]",
        ),
        (
            lambda m: m.fit_bounds([[45, 3], [46, 4]], max_zoom=np.int64(5)),
            '"maxZoom": 5',
        ),
    ],
)
def test_numpy_option_values(add_element, expected):
    m = folium.Map()
    add_element(m)
    out = normalize(m.get_root().render())
    assert expected in out


@pytest.mark.parametrize(
    "layer",
    [
        folium.FeatureGroup(),
        folium.GeoJson({"type": "Point", "coordinates": [0, 0]}),
        folium.TileLayer("OpenStreetMap"),
    ],
    ids=["FeatureGroup", "GeoJson", "TileLayer"],
)
def test_colormap_in_layer(layer):
    """The legend is added to the map, and shown together with the layer."""
    m = Map(tiles=None)
    layer.add_to(m)
    colormap = LinearColormap(["red", "blue"]).add_to(layer)
    out = normalize(m.get_root().render())

    assert f"{colormap.get_name()}.legend.addTo({m.get_name()});" in out
    expected = normalize(f"""
        const map = {m.get_name()};
        const layer = {layer.get_name()};
        const colormap = {colormap.get_name()};
    """)
    assert out.count(expected) == 1
    # The colormap has to be defined before we can use it.
    assert out.index(f"var {colormap.get_name()} = ") < out.index(expected)


def test_colormap_in_layer_render_again():
    """Showing a map, then changing it and showing it again is common in notebooks."""
    m = Map(tiles=None)
    layer = folium.FeatureGroup().add_to(m)
    first = LinearColormap(["red", "blue"]).add_to(layer)
    m.get_root().render()
    second = LinearColormap(["red", "blue"]).add_to(layer)
    out = normalize(m.get_root().render())

    for colormap in (first, second):
        name = colormap.get_name()
        assert out.count(f"const colormap = {name};") == 1
        assert out.index(f"var {name} = ") < out.index(f"const colormap = {name};")


def test_colormap_in_layer_without_map():
    layer = folium.FeatureGroup().add_to(folium.Figure())
    LinearColormap(["red", "blue"]).add_to(layer)
    with pytest.raises(ValueError, match="without finding"):
        layer.render()


def test_keep_in_front_with_two_maps_in_a_figure():
    figure = Figure()
    for _ in range(2):
        m = Map().add_to(figure)
        layer = folium.FeatureGroup().add_to(m)
        m.keep_in_front(layer)
    out = figure.render()

    handlers = re.findall(r'\.on\("overlayadd", (\w+)\);', out)
    assert len(set(handlers)) == 2
    for handler in handlers:
        assert out.count(f"function {handler}(") == 1
        assert f"$(document).ready({handler});" in out
