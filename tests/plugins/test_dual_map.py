"""
Test DualMap
------------
"""

import re

import pytest

import folium
import folium.plugins
from folium.elements import EventHandler
from folium.template import Template
from folium.utilities import JsCode, normalize


def test_dual_map():
    m = folium.plugins.DualMap((0, 0))

    folium.FeatureGroup(name="both").add_to(m)
    folium.FeatureGroup(name="left").add_to(m.m1)
    folium.FeatureGroup(name="right").add_to(m.m2)

    figure = m.get_root()
    assert isinstance(figure, folium.Figure)
    out = normalize(figure.render())

    script = '<script src="https://cdn.jsdelivr.net/gh/jieter/Leaflet.Sync@0.2.4/L.Map.Sync.min.js"></script>'  # noqa
    assert script in out

    tmpl = Template("""
        {{ this.m1.get_name() }}.sync({{ this.m2.get_name() }});
        {{ this.m2.get_name() }}.sync({{ this.m1.get_name() }});
    """)

    assert normalize(tmpl.render(this=m)) in out


def test_dual_map_add_child_returns_self():
    m = folium.plugins.DualMap((0, 0))
    assert m.add_child(folium.Marker((0, 0))) is m
    # Chaining add_child calls adds every child to both maps.
    m.add_child(folium.Marker((1, 1))).add_child(folium.Marker((2, 2)))
    assert len(m.children_for_m2) == 3


def test_dual_map_tile_layer():
    """Each map gets a tile layer of its own if a TileLayer is passed as tiles."""
    tiles = folium.TileLayer("OpenStreetMap")
    m = folium.plugins.DualMap((0, 0), tiles=tiles)
    control = folium.LayerControl().add_to(m)
    folium.plugins.GroupedLayerControl({}, base_layers=[tiles]).add_to(m)

    out = normalize(m.get_root().render())
    # The layer is in the grouped control, so not in the regular one.
    assert control.base_layers == {}
    assert m._copies_for_m2[control].base_layers == {}
    layers = [next(iter(side._children.values())) for side in (m.m1, m.m2)]
    assert layers[0] is tiles
    assert layers[1] is not tiles
    for side, layer in zip((m.m1, m.m2), layers):
        name = layer.get_name()
        assert out.count(f"var {name} = L.tileLayer(") == 1
        assert out.count(f"{name}.addTo({side.get_name()});") == 1
        assert out.index(f"var {side.get_name()} = L.map(") < out.index(f"var {name} =")
        # The control of each map uses the layer of that map.
        assert f'"openstreetmap" : {name},' in out


def test_dual_map_tile_layer_control_on_second_map():
    m = folium.plugins.DualMap((0, 0), tiles=folium.TileLayer("OpenStreetMap"))
    control = folium.LayerControl().add_to(m.m2)
    m.get_root().render()

    layer = next(iter(m.m2._children.values()))
    assert control.base_layers == {"openstreetmap": layer.get_name()}


def test_dual_map_bounds():
    m = folium.plugins.DualMap(tiles=None)
    assert m.get_bounds() == [[None, None], [None, None]]

    folium.Marker((43.19, 77.02)).add_to(m.m2)
    assert m.get_bounds() == [[43.19, 77.02], [43.19, 77.02]]

    folium.Marker((43.20, 76.85)).add_to(m.m1)
    folium.Marker((43.25, 76.96)).add_to(m)
    expected = [[43.19, 76.85], [43.25, 77.02]]
    assert m.get_bounds() == expected

    # Shared markers are copied to the second map only when rendering.
    m.get_root().render()
    assert m.get_bounds() == expected


def test_dual_map_layer_control_order():
    def overlays(side):
        control = next(
            child
            for child in side._children.values()
            if isinstance(child, folium.LayerControl)
        )
        return list(control.overlays)

    m = folium.plugins.DualMap((0, 0))
    folium.FeatureGroup(name="first").add_to(m)
    m.get_root().render()

    folium.FeatureGroup(name="second").add_to(m)
    folium.FeatureGroup(name="right only").add_to(m.m2)
    folium.FeatureGroup(name="third").add_to(m)
    folium.LayerControl().add_to(m)
    m.get_root().render()

    assert overlays(m.m1) == ["first", "second", "third"]
    assert overlays(m.m2) == ["first", "second", "right only", "third"]


@pytest.mark.parametrize("initially_shown", [True, False])
def test_dual_map_layer_visibility_on_repeated_render(initially_shown):
    m = folium.plugins.DualMap(tiles=None)
    layer = folium.FeatureGroup(name="Cycling", show=initially_shown).add_to(m)
    folium.LayerControl().add_to(m)

    for show in (initially_shown, not initially_shown, False, True):
        layer.show = show
        out = m.get_root().render()
        for side in (m.m1, m.m2):
            group, control = side._children.values()
            add_layer = f"{group.get_name()}.addTo({side.get_name()});"
            assert out.count(add_layer) == int(show)
            assert control.overlays == {"Cycling": group.get_name()}


def test_dual_map_timestamped_wms_visibility_on_repeated_render():
    m = folium.plugins.DualMap(tiles=None)
    layer = folium.WmsTileLayer("https://example.com/wms", layers="a").add_to(m)
    folium.plugins.TimestampedWmsTileLayers(layer).add_to(m)

    for show in (True, False, True):
        layer.show = show
        out = m.get_root().render()
        for side, wms in ((m.m1, layer), (m.m2, m._copies_for_m2[layer])):
            # Both the original layer and its time wrapper honor the show flag.
            add_layer = f"{wms.get_name()}.addTo({side.get_name()});"
            assert out.count(add_layer) == (2 if show else 0)


def test_dual_map_passes_render_kwargs_to_shared_layers():
    class CustomGroup(folium.FeatureGroup):
        def render(self, **kwargs):
            self.render_kwargs = kwargs
            super().render(**kwargs)

    m = folium.plugins.DualMap(tiles=None)
    layer = CustomGroup().add_to(m)
    for show, detail in ((True, "low"), (False, "high")):
        layer.show = show
        m.get_root().render(detail=detail)
        assert m._copies_for_m2[layer].render_kwargs == {"detail": detail}


def test_dual_map_colormap_in_layer():
    """The copy for the second map gets its own legend, on the second map."""
    m = folium.plugins.DualMap((0, 0), tiles=None)
    group = folium.FeatureGroup().add_to(m)
    folium.LinearColormap(["red", "blue"]).add_to(group)
    out = normalize(m.get_root().render())

    assert out.count(f".legend.addTo({m.m1.get_name()});") == 1
    assert out.count(f".legend.addTo({m.m2.get_name()});") == 1
    assert out.count(f"const map = {m.m1.get_name()};") == 1
    assert out.count(f"const map = {m.m2.get_name()};") == 1


@pytest.mark.parametrize(
    "element",
    [
        folium.ClickForLatLng,
        folium.ClickForMarker,
        folium.FitOverlays,
        folium.LatLngPopup,
    ],
)
def test_dual_map_event_handlers(element):
    """Both maps are in one script, so each needs a handler with its own name."""
    m = folium.plugins.DualMap((0, 0))
    element().add_to(m)
    out = m.get_root().render()

    handlers = re.findall(r"\.on\('(?:click|overlayadd)', (\w+)\);", out)
    assert len(set(handlers)) == 2
    for handler in handlers:
        assert out.count(f"function {handler}(") == 1


def test_dual_map_plugin_uses_layer_on_same_map():
    """A plugin for another element uses the copy of it on the second map."""
    m = folium.plugins.DualMap((0, 0), tiles=None)
    cluster = folium.plugins.MarkerCluster().add_to(m)
    folium.plugins.FeatureGroupSubGroup(cluster).add_to(m)
    layer = folium.FeatureGroup().add_to(m)
    folium.plugins.Search(layer).add_to(m)
    m.get_root().render()

    for side in (m.m1, m.m2):
        children = {type(child): child for child in side._children.values()}
        assert (
            children[folium.plugins.FeatureGroupSubGroup]._group
            is children[folium.plugins.MarkerCluster]
        )
        assert children[folium.plugins.Search].layer is children[folium.FeatureGroup]


def get_scripts(m):
    """Render a dual map and return the script of each of the two maps."""
    m.get_root().render()
    scripts = []
    for side in (m.m1, m.m2):
        script = "".join(
            child._template.module.script(child, {})
            for child in side._children.values()
        )
        scripts.append(normalize(script))
    return scripts


def test_dual_map_grouped_layer_control():
    """Each control uses the layers of its own map."""
    m = folium.plugins.DualMap((0, 0), tiles=None)
    folium.TileLayer("OpenStreetMap", name="base").add_to(m)
    folium.FeatureGroup(name="shown").add_to(m)
    folium.FeatureGroup(name="hidden", show=False).add_to(m)
    base, shown, hidden = m.m1._children.values()
    folium.plugins.GroupedLayerControl(
        {"group": [shown, hidden]}, base_layers=[base]
    ).add_to(m)

    scripts = get_scripts(m)
    for side, script in zip((m.m1, m.m2), scripts):
        base, shown, hidden, _ = side._children.values()
        expected = f"""
            L.control.groupedLayers(
                {{
                    "base" : {base.get_name()},
                }},
                {{
                    "group" : {{
                        "shown" : {shown.get_name()},
                        "hidden" : {hidden.get_name()},
                    }},
                }},
                {{"exclusiveGroups": ["group",],}},
            ).addTo({side.get_name()});
            {hidden.get_name()}.remove();
        """
        assert normalize(expected) in script


def test_dual_map_tree_layer_control():
    """Each control uses the layers of its own map, also deep in the tree."""
    m = folium.plugins.DualMap((0, 0), tiles=None)
    group = folium.FeatureGroup().add_to(m)
    marker = folium.Marker((0, 0)).add_to(group)
    tree = {
        "label": "all",
        "children": [
            {"label": "group", "layer": group},
            {"label": "more", "children": [{"label": "marker", "layer": marker}]},
        ],
    }
    folium.plugins.TreeLayerControl(overlay_tree=tree).add_to(m)

    scripts = get_scripts(m)
    for side, script in zip((m.m1, m.m2), scripts):
        group_copy = next(iter(side._children.values()))
        marker_copy = next(iter(group_copy._children.values()))
        assert f'"label": "group","layer": {group_copy.get_name()}' in script
        assert f'"label": "marker","layer": {marker_copy.get_name()}' in script
    # The tree that was passed in is left alone.
    assert tree["children"][0]["layer"] is group


def test_dual_map_keep_in_front():
    """Each map keeps its own layers in front, also when rendered again."""
    m = folium.plugins.DualMap((0, 0), tiles=None)
    group = folium.FeatureGroup().add_to(m)
    nested = folium.FeatureGroup().add_to(group)
    right_only = folium.FeatureGroup().add_to(m.m2)
    m.keep_in_front(group, nested)
    m.m2.keep_in_front(right_only)

    for _ in range(2):
        out = normalize(m.get_root().render())
        group_copy = next(iter(m.m2._children.values()))
        nested_copy = next(iter(group_copy._children.values()))
        for side, layers in (
            (m.m1, [group, nested]),
            (m.m2, [group_copy, nested_copy, right_only]),
        ):
            name = f"{side.get_name()}_objects_in_front"
            calls = "".join(f"{layer.get_name()}.bringToFront();" for layer in layers)
            assert out.count(f"function {name}()") == 1
            assert normalize(f"function {name}() {{{calls}}};") in out
            assert out.count(f"var {side.get_name()} = L.map(") == 1


def test_dual_map_js_code_parameters():
    """An element in the parameters of a JsCode object is on the same map."""
    m = folium.plugins.DualMap((0, 0), tiles=None)
    group = folium.FeatureGroup().add_to(m)
    marker = folium.Marker((0, 0)).add_to(m)
    handler = JsCode("() => %(group)s.remove()", group=group)
    marker.add_child(EventHandler("click", handler))
    m.get_root().render()

    for side in (m.m1, m.m2):
        group_copy, marker_copy = side._children.values()
        handler_copy = next(iter(marker_copy._children.values())).handler
        assert handler_copy.js_code == f"() => {group_copy.get_name()}.remove()"


@pytest.mark.parametrize("method", ["on", "once"])
def test_dual_map_handler_uses_marker_on_same_map(method):
    m = folium.plugins.DualMap((0, 0), tiles=None)
    marker = folium.Marker((0, 0), popup="here").add_to(m)
    getattr(m, method)(click=JsCode("() => %(pin)s.openPopup()", pin=marker))

    for _ in range(2):
        html = normalize(m.get_root().render())
        for side in (m.m1, m.m2):
            pin, _ = side._children.values()
            callback = f"() => {pin.get_name()}.openPopup()"
            assert html.count(f'{side.get_name()}.{method}("click",{callback});') == 1


@pytest.mark.parametrize("lazy", [False, True])
@pytest.mark.parametrize(
    "chart_class, function",
    [(folium.Vega, "vega_parse"), (folium.VegaLite, "vegaEmbed")],
)
def test_dual_map_chart_in_popup(chart_class, function, lazy):
    """The popup on each map only has its own chart, also when rendered again."""
    m = folium.plugins.DualMap((0, 0), tiles=None)
    popup = folium.Popup("some text", lazy=lazy)
    chart_class({}).add_to(popup)
    folium.Marker((0, 0), popup=popup).add_to(m)

    for _ in range(2):
        out = m.get_root().render()
        assert out.count("some text") == 2
        assert len(re.findall(rf"(?<!function ){function}\(", out)) == 2
        for side in (m.m1, m.m2):
            marker = next(iter(side._children.values()))
            chart = next(iter(next(iter(marker._children.values()))._children.values()))
            assert out.count(f'<div id="{chart.get_name()}"></div>') == 1
