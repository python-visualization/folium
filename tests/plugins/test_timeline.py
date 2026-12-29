"""
Test Timeline
-----------------------

"""

import json

import folium
from folium import plugins
from folium.features import GeoJsonPopup
from folium.template import Template
from folium.utilities import normalize


def test_timeline():
    m = folium.Map()

    data = json.load(open("./examples/data/historical_country_borders.json"))
    timeline = plugins.Timeline(
        data,
    ).add_to(m)
    GeoJsonPopup(fields=["name"], labels=True).add_to(timeline)
    slider = (
        plugins.TimelineSlider(
            auto_play=False,
            show_ticks=True,
            enable_keyboard_controls=True,
            playback_duration=30000,
        )
        .add_timelines(timeline)
        .add_to(m)
    )

    out = normalize(m._parent.render())

    # Verify the imports.
    assert (
        '<script src="https://cdn.jsdelivr.net/npm/leaflet.timeline@1.6.0/dist/leaflet.timeline.min.js"></script>'
        in out
    )
    assert (
        '<script src="https://cdnjs.cloudflare.com/ajax/libs/moment.js/2.18.1/moment.min.js"></script>'
        in out
    )

    # Verify that the script is okay.
    tmpl = Template("""
          {% macro header(this,kwargs) %}
              <style>
                  .leaflet-bottom.leaflet-left {
                      width: 100%;
                  }
                  .leaflet-control-container .leaflet-timeline-controls {
                      box-sizing: border-box;
                      width: 100%;
                      margin: 0;
                      margin-bottom: 15px;
                  }
              </style>
          {% endmacro %}

          {% macro script(this, kwargs) %}
            var {{ this.get_name() }}_options = {{ this.options|tojavascript }};
            {% for key, value in this.functions.items() %}
              {{ this.get_name() }}_options["{{key}}"] = {{ value }};
            {% endfor %}

            var {{ this.get_name() }} = L.timelineSliderControl(
                {{ this.get_name() }}_options
            );
            {{ this.get_name() }}.addTo({{ this._parent.get_name() }});

            {% for timeline in this.timelines %}
                {{ this.get_name() }}.addTimelines({{ timeline.get_name() }});
            {% endfor %}

          {% endmacro %}
      """)  # noqa
    expected = normalize(tmpl.render(this=slider))
    assert expected in out


def test_timeline_layer_options():
    m = folium.Map()
    data = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {"start": 1, "end": 2},
                "geometry": {"type": "Point", "coordinates": [0, 0]},
            }
        ],
    }
    hidden = plugins.Timeline(data, name="Hidden", show=False).add_to(m)
    shown = plugins.Timeline(data, name="Shown").add_to(m)
    plugins.Timeline(data, name="Not in control", control=False).add_to(m)
    layer_control = folium.LayerControl().add_to(m)

    out = normalize(m._parent.render())

    assert hidden.layer_name == "Hidden"
    assert '"name"' not in out
    assert f"{hidden.get_name()}.addTo(" not in out
    assert out.count(f"{shown.get_name()}.addTo(") == 1
    assert list(layer_control.overlays) == ["Hidden", "Shown"]


FEATURE = {
    "type": "Feature",
    "properties": {"start": 1970, "end": 2020},
    "geometry": {"type": "Point", "coordinates": [10, 50]},
}


def test_timeline_without_slider_loads_scripts():
    m = folium.Map()
    plugins.Timeline(FEATURE).add_to(m)

    out = normalize(m._parent.render())

    for _, url in plugins.Timeline.default_js:
        assert out.count(f'<script src="{url}"></script>') == 1


def test_timeline_single_feature():
    timeline = plugins.Timeline(FEATURE)

    assert timeline.data == {"type": "FeatureCollection", "features": [FEATURE]}
    assert timeline.get_bounds() == [[50, 10], [50, 10]]


def test_timeline_slider_with_date_strings():
    m = folium.Map()
    plugins.TimelineSlider(start="2020-03-15", end="2020-04-01").add_to(m)

    out = normalize(m.get_root().render())

    assert '"start": new Date("2020-03-15").getTime(),' in out
    assert '"end": new Date("2020-04-01").getTime(),' in out


def test_timeline_slider_with_numeric_strings():
    m = folium.Map()
    plugins.TimelineSlider(start="1950", end="2000").add_to(m)

    out = normalize(m.get_root().render())

    assert '"start": 1950.0,' in out
    assert '"end": 2000.0,' in out


def test_timeline_slider_escapes_date_strings():
    m = folium.Map()
    plugins.TimelineSlider(start="</script><b>", end="</script><i>").add_to(m)

    out = m.get_root().render()

    assert "</script><b>" not in out
    assert "</script><i>" not in out
    assert r'new Date("\u003c/script\u003e\u003cb\u003e").getTime()' in out


def test_timeline_slider_escapes_date_options():
    m = folium.Map()
    plugins.TimelineSlider(date_options='D "de" MMMM\\').add_to(m)

    out = m.get_root().render()

    assert r'newdate.format("D \"de\" MMMM\\");' in out
