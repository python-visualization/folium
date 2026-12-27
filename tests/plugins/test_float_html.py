import folium
from folium.plugins import FloatHtml


def test_float_html_renders_content_and_position():
    m = folium.Map()
    panel = FloatHtml("<b>Map notes</b>", bottom=5, left=10, width="200px")
    panel.add_to(m)
    output = m.get_root().render()

    assert f'<div id="{panel.get_name()}"><b>Map notes</b></div>' in output
    assert f"#{panel.get_name()}" in output
    assert "position: absolute" in output
    assert "bottom: 5%" in output
    assert "left: 10%" in output
    assert "width: 200px" in output


def test_float_html_panels_have_independent_positions():
    m = folium.Map()
    first = FloatHtml("First", bottom=5, left=10).add_to(m)
    second = FloatHtml("Second", bottom=25, left=30).add_to(m)
    output = m.get_root().render()

    assert first.get_name() != second.get_name()
    assert f'<div id="{first.get_name()}">First</div>' in output
    assert f'<div id="{second.get_name()}">Second</div>' in output
    assert "bottom: 25%" in output
    assert "left: 30%" in output
