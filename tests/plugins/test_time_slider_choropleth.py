"""
tests TimeSliderChoropleth
--------------------------

"""

import json
import os
import shutil
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest
from branca.colormap import linear

import folium
from folium.plugins import TimeSliderChoropleth
from folium.utilities import normalize


@pytest.mark.xfail(sys.version_info[0:2] == (3, 8), reason="too modern for py38")
def test_timedynamic_geo_json():
    """
    tests folium.plugins.TimeSliderChoropleth
    """
    import geodatasets
    import geopandas as gpd

    datapath = geodatasets.get_path("naturalearth land")
    gdf = gpd.read_file(datapath)

    """
    Timestamps, start date is carefully chosen to be earlier than 2001-09-09
    (9 digit timestamp), end date is later (10 digits). This is to ensure an
    integer sort is used (and not a string sort were '2' > '10').
    datetime.strftime('%s') on Windows just generates date and not timestamp so avoid.
    """
    n_periods = 3
    dt_range = pd.Series(pd.date_range("2001-08-1", periods=n_periods, freq="ME"))
    dt_index = [f"{dt.timestamp():.0f}" for dt in dt_range]

    styledata = {}

    for country in gdf.index:
        pdf = pd.DataFrame(
            {
                "color": np.random.normal(size=n_periods),
                "opacity": np.random.normal(size=n_periods),
            },
            index=dt_index,
        )
        styledata[country] = pdf.cumsum()

    max_color, min_color = 0, 0

    for country, data in styledata.items():
        max_color = max(max_color, data["color"].max())
        min_color = min(max_color, data["color"].min())

    cmap = linear.PuRd_09.scale(min_color, max_color)

    # Define function to normalize column into range [0,1]
    def norm(col):
        return (col - col.min()) / (col.max() - col.min())

    for country, data in styledata.items():
        data["color"] = data["color"].apply(cmap)
        data["opacity"] = norm(data["opacity"])

    styledict = {
        str(country): data.to_dict(orient="index")
        for country, data in styledata.items()
    }

    m = folium.Map((0, 0), zoom_start=2)

    time_slider_choropleth = TimeSliderChoropleth(gdf.to_json(), styledict)
    time_slider_choropleth.add_to(m)

    rendered = time_slider_choropleth._template.module.script(time_slider_choropleth)

    m._repr_html_()
    out = normalize(m._parent.render())
    assert '<script src="https://d3js.org/d3.v4.min.js"></script>' in out

    # We verify that data has been inserted correctly
    expected_timestamps = sorted(dt_index, key=int)  # numeric sort
    expected_timestamps = f"let timestamps = {expected_timestamps};"
    expected_timestamps = expected_timestamps.split(";")[0].strip().replace("'", '"')
    rendered_timestamps = rendered.strip(" \n{").split(";")[0].strip()
    assert expected_timestamps == rendered_timestamps

    expected_styledict = normalize(json.dumps(styledict, sort_keys=True))
    assert expected_styledict in normalize(rendered)


def test_slider_overlays_map():
    # the slider must not push the map (and its attribution) out of view,
    # so it is positioned as an overlay instead of a block element
    geojson = json.dumps(
        {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "id": "0",
                    "properties": {},
                    "geometry": {
                        "type": "Polygon",
                        "coordinates": [[[0, 0], [0, 1], [1, 1], [1, 0], [0, 0]]],
                    },
                }
            ],
        }
    )
    styledict = {"0": {"1420070400": {"color": "#ff0000", "opacity": 0.5}}}

    m = folium.Map((0, 0), zoom_start=2)
    plugin = TimeSliderChoropleth(geojson, styledict)
    plugin.add_to(m)
    rendered = plugin._template.module.script(plugin)

    assert '.style("position", "absolute")' in rendered


def test_stroke_style_only_targets_own_features():
    # the stroke and fill reset must not restyle paths of other layers
    geojson = json.dumps(
        {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "id": "0",
                    "properties": {},
                    "geometry": {
                        "type": "Polygon",
                        "coordinates": [[[0, 0], [0, 1], [1, 1], [1, 0], [0, 0]]],
                    },
                }
            ],
        }
    )
    styledict = {"0": {"1420070400": {"color": "#ff0000", "opacity": 0.5}}}

    m = folium.Map((0, 0), zoom_start=2)
    folium.GeoJson(geojson, name="other").add_to(m)
    plugin = TimeSliderChoropleth(geojson, styledict)
    plugin.add_to(m)
    rendered = plugin._template.module.script(plugin)

    assert "d3.selectAll('path')" not in rendered
    selector = f"d3.selectAll('path[id^=\"{plugin.get_name()}-feature-\"]')"
    assert selector in rendered


def test_sparse_timestamps_clear_the_previous_fill():
    data = {"type": "FeatureCollection", "features": []}
    styledict = {
        "a": {"100": {"color": "red", "opacity": 0.8}},
        "b": {"200": {"color": "blue", "opacity": 0.5}},
    }
    plugin = TimeSliderChoropleth(data, styledict)
    plugin.add_to(folium.Map())
    rendered = normalize(plugin._template.module.script(plugin))

    # Apply the transparent default even when the new timestamp has no entry.
    assert normalize("""
        let style = styledict[feature_id][current_timestamp] || {
            color: 'white', opacity: 0
        };
        """) in rendered
    assert normalize(".style('fill-opacity', style.opacity)") in rendered


@pytest.fixture
def highlight_script():
    data = {"type": "FeatureCollection", "features": []}
    styledict = {
        "current": {"0": {"color": "red", "opacity": 0.5}},
        "later": {"1": {"color": "blue", "opacity": 0.8}},
    }
    plugin = TimeSliderChoropleth(data, styledict, highlight=True)
    plugin.add_to(folium.Map())
    script = plugin._template.module.script(plugin)
    # Isolate the rendered data and event handlers from the slider UI and Leaflet.
    variables = script[
        script.index("let timestamps") : script.index("function formatDate")
    ]
    handlers = script[
        script.index("let onEachFeature") : script.index(f"var {plugin.get_name()} =")
    ]
    return variables + handlers


def test_highlight_guards_missing_styles(highlight_script):
    rendered = normalize(highlight_script)
    assert "const styles = styledict[feature.id];" in rendered
    for event in ("mouseover", "mouseout"):
        guard = normalize(f"""
            {event}: function(e) {{
                if (styles && styles[current_timestamp]) {{
        """)
        assert guard in rendered


@pytest.mark.skipif(shutil.which("node") is None, reason="requires Node.js")
def test_highlight_sparse_data(highlight_script):
    check = """
        const assert = require("assert");
        const changes = [];
        const CSS = {escape: id => id};
        const d3 = {selectAll: () => ({style: (key, value) => changes.push([key, value])})};
        for (const id of ["missing", "later", "current"]) {
            changes.length = 0;
            const feature = {id};
            const event = {target: {feature}};
            onEachFeature(feature, {on(handlers) {
                handlers.mouseover(event);
                handlers.mouseout(event);
            }});
            const expected = id === "current" ? [["fill-opacity", 1], ["fill-opacity", 0.5]] : [];
            assert.deepStrictEqual(changes, expected);
        }
    """
    subprocess.run(["node"], input=highlight_script + check, text=True, check=True)


@pytest.mark.skipif(shutil.which("node") is None, reason="requires Node.js")
def test_click_zooms_the_map_when_added_to_a_feature_group():
    data = {"type": "FeatureCollection", "features": []}
    plugin = TimeSliderChoropleth(data, {"a": {"0": {}}}, highlight=True)
    group = folium.FeatureGroup().add_to(folium.Map())
    plugin.add_to(group)
    script = plugin._template.module.script(plugin)
    handlers = script[
        script.index("let onEachFeature") : script.index(f"var {plugin.get_name()} =")
    ]
    check = f"""
        const assert = require("assert");
        const styledict = {{}};
        const {group.get_name()} = {{}};  // a layer group has no fitBounds
        const zoomed = [];
        const _map = {{fitBounds: bounds => zoomed.push(bounds)}};
        onEachFeature({{id: "a"}}, {{on(events) {{
            events.click({{target: {{_map, getBounds: () => "bounds"}}}});
        }}}});
        assert.deepStrictEqual(zoomed, ["bounds"]);
    """
    subprocess.run(["node"], input=handlers + check, text=True, check=True)


@pytest.mark.skipif(shutil.which("node") is None, reason="requires Node.js")
def test_click_on_a_point():
    data = {"type": "FeatureCollection", "features": []}
    plugin = TimeSliderChoropleth(data, {"a": {"0": {}}}, highlight=True)
    plugin.add_to(folium.Map())
    script = plugin._template.module.script(plugin)
    handlers = script[
        script.index("let onEachFeature") : script.index(f"var {plugin.get_name()} =")
    ]
    check = """
        const styledict = {};
        const marker = {_map: {}};  // a marker has no getBounds
        onEachFeature({id: "a"}, {on(events) { events.click({target: marker}); }});
    """
    subprocess.run(["node"], input=handlers + check, text=True, check=True)


@pytest.mark.skipif(shutil.which("node") is None, reason="requires Node.js")
def test_path_ids_of_geometry_collections_and_points():
    data = {"type": "FeatureCollection", "features": []}
    plugin = TimeSliderChoropleth(data, {"a": {"0": {}}}).add_to(folium.Map())
    name = plugin.get_name()
    script = plugin._template.module.script(plugin)
    on_add = script[script.index("let onOverlayAdd") : script.index(f"{name}.on('add'")]
    check = f"""
        const assert = require("assert");
        class LayerGroup {{
            constructor(...layers) {{ this.layers = layers; }}
            eachLayer(fn) {{ this.layers.forEach(fn); }}
        }}
        class Path {{ _path = {{}}; }}
        class Marker {{}}
        const L = {{LayerGroup, Path}};
        const chain = {{show: () => chain, attr: () => chain}};
        const $ = () => chain;
        const d3 = {{selectAll: () => chain}};
        const fill_map = () => {{}};

        const [polygon, line, nested] = [new Path(), new Path(), new Path()];
        const collection = new LayerGroup(line, new Marker(), new LayerGroup(nested));
        const point = new Marker();
        polygon.feature = {{id: "polygon"}};
        collection.feature = {{id: "collection"}};
        point.feature = {{id: "point"}};
        const {name} = new LayerGroup(collection, point, polygon);

        onOverlayAdd();
        assert.strictEqual(polygon._path.id, "{name}-feature-polygon");
        assert.strictEqual(line._path.id, "{name}-feature-collection");
        assert.strictEqual(nested._path.id, "{name}-feature-collection");
    """
    subprocess.run(["node"], input=on_add + check, text=True, check=True)


@pytest.mark.parametrize(
    "kwargs, expected",
    [
        ({}, '"5,5"'),
        ({"stroke_dash_array": "10,2"}, '"10,2"'),
        # d3 removes an attribute that is set to null, so the border is solid
        ({"stroke_dash_array": None}, "null"),
    ],
)
def test_stroke_dash_array(kwargs, expected):
    data = {"type": "FeatureCollection", "features": []}
    plugin = TimeSliderChoropleth(data, {"a": {"100": {}}}, **kwargs)
    plugin.add_to(folium.Map())
    rendered = plugin._template.module.script(plugin)

    assert f".attr('stroke-dasharray', {expected})" in rendered


@pytest.mark.skipif(shutil.which("node") is None, reason="requires Node.js")
def test_feature_ids_with_css_metacharacters():
    data = {"type": "FeatureCollection", "features": []}
    styles = {key: {"0": {"color": "red"}} for key in ("New York", "US.CA")}
    plugin = TimeSliderChoropleth(data, styles)
    plugin.add_to(folium.Map())
    script = plugin._template.module.script(plugin)
    variables = script[
        script.index("let timestamps") : script.index("function formatDate")
    ]
    start = script.index("let fill_map")
    fill = script[start : script.index("d3.select(", start)]
    check = r"""
        const assert = require("assert");
        const CSS = {escape: id => id.replace(/[ .]/g, "\\$&")};
        const selectors = [];
        const d3 = {selectAll(selector) {
            selectors.push(selector.split("-feature-")[1]);
            return {attr() {return this;}, style() {return this;}};
        }};
        fill_map();
        assert.deepStrictEqual(selectors, ["New\\ York", "US\\.CA"]);
    """
    subprocess.run(["node"], input=variables + fill + check, text=True, check=True)


def test_bounds():
    data = {
        "type": "Feature",
        "id": "a",
        "properties": {},
        "geometry": {"type": "LineString", "coordinates": [[10, 50], [12, 52]]},
    }
    m = folium.Map()
    TimeSliderChoropleth(data, {"a": {"100": {}}}).add_to(m)

    assert m.get_bounds() == [[50, 10], [52, 12]]


@pytest.mark.skipif(shutil.which("node") is None, reason="requires Node.js")
@pytest.mark.parametrize("properties", [None, {}, {"style": {"color": "red"}}])
def test_style_with_optional_properties(properties):
    data = {
        "type": "Feature",
        "id": "a",
        "properties": properties,
        "geometry": {"type": "Point", "coordinates": [0, 0]},
    }
    plugin = TimeSliderChoropleth(data, {"a": {"100": {}}})
    plugin.add_to(folium.Map())
    script = plugin._template.module.script(plugin)
    start = script.index(f"{plugin.get_name()}.setStyle(")
    set_style = script[start : script.index("let onOverlayAdd")]

    expected = (properties or {}).get("style")
    check = f"""
        const assert = require("assert");
        const feature = {json.dumps(data)};
        let style;
        const {plugin.get_name()} = {{setStyle: (func) => {{ style = func(feature); }}}};
        {set_style}
        assert.deepStrictEqual(style || null, {json.dumps(expected)});
    """
    subprocess.run(["node"], input=check, text=True, check=True)


def test_shared_timestamp_with_integer_and_string_keys():
    data = {"type": "FeatureCollection", "features": []}
    styles = {"a": {10: {}, 2.0: {}}, "b": {"10": {}}}
    plugin = TimeSliderChoropleth(data, styles, init_timestamp=-1)
    assert list(map(str, plugin.timestamps)) == ["2.0", "10"]
    assert plugin.init_timestamp == 1


@pytest.mark.skipif(shutil.which("node") is None, reason="requires Node.js")
@pytest.mark.parametrize("timestamp", ["1577836800", 1577836800, 1577836800.0])
def test_timestamp_types(timestamp):
    data = {"type": "FeatureCollection", "features": []}
    plugin = TimeSliderChoropleth(data, {"a": {timestamp: {"color": "red"}}})
    plugin.add_to(folium.Map())
    script = plugin._template.module.script(plugin)
    variables = script[
        script.index("let timestamps") : script.index("function formatDate")
    ]
    check = """
        const assert = require("assert");
        assert.deepStrictEqual(styledict["a"][current_timestamp], {color: "red"});
        assert.strictEqual(parseInt(current_timestamp), 1577836800);
    """
    subprocess.run(["node"], input=variables + check, text=True, check=True)


@pytest.mark.skipif(shutil.which("node") is None, reason="requires Node.js")
@pytest.mark.parametrize(
    "first_day, timezone",
    [
        # midnight UTC, as in the documentation: the same days for every reader
        (1767225600, "America/New_York"),
        (1767225600, "Europe/London"),
        (1767225600, "Asia/Tokyo"),
        # midnight in Tokyo: not whole days in UTC, so shown in local time
        (1767193200, "Asia/Tokyo"),
    ],
)
def test_dates_in_the_timezone_of_the_reader(first_day, timezone):
    data = {"type": "FeatureCollection", "features": []}
    styles = {str(first_day + day * 86400): {"color": "red"} for day in range(3)}
    plugin = TimeSliderChoropleth(data, {"a": styles}, date_options="YYYY-MM-DD")
    plugin.add_to(folium.Map())
    script = plugin._template.module.script(plugin)
    format_date = script[
        script.index("let timestamps") : script.index("let slider_body")
    ]
    check = """
        const assert = require("assert");
        // Stand-in for Moment.js, which the page loads from a CDN.
        function moment(ms) {
            return moment.utc(ms - new Date(ms).getTimezoneOffset() * 60000);
        }
        moment.utc = ms => ({format: () => new Date(ms).toISOString().slice(0, 10)});
        const dates = timestamps.map(timestamp => formatDate(parseInt(timestamp) * 1000));
        assert.deepStrictEqual(dates, ["2026-01-01", "2026-01-02", "2026-01-03"]);
    """
    env = {**os.environ, "TZ": timezone}
    subprocess.run(["node"], input=format_date + check, text=True, check=True, env=env)


@pytest.mark.parametrize("key", [str, float])
def test_fractional_seconds_in_chronological_order(key):
    data = {"type": "FeatureCollection", "features": []}
    times = [10.5, 2.75, 2.25]
    styles = {"a": {key(time): {} for time in times}}
    plugin = TimeSliderChoropleth(data, styles, init_timestamp=-1)

    assert plugin.timestamps == [key(2.25), key(2.75), key(10.5)]
    assert plugin.timestamps[plugin.init_timestamp] == key(10.5)


@pytest.mark.parametrize("timestamp", [np.int64(86400), "86400"])
def test_timestamp_keys_match_slider_labels(timestamp):
    data = {"type": "FeatureCollection", "features": []}
    styles = {"a": {0: {"color": "red"}, timestamp: {"color": "blue"}}}
    plugin = TimeSliderChoropleth(data, styles).add_to(folium.Map())
    script = plugin._template.module.script(plugin)

    assert 'let timestamps = ["0", "86400"];' in script
    assert (
        'let styledict = {"a": {"0": {"color": "red"}, "86400": {"color": "blue"}}};'
        in script
    )
