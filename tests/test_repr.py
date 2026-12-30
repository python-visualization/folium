""" "
Folium _repr_*_ Tests
---------------------

"""

import io
from pathlib import Path

import PIL.Image
import pytest

import folium


@pytest.fixture
def m():
    yield folium.Map(png_enabled=False)


@pytest.fixture
def m_png():
    yield folium.Map(png_enabled=True)


def test__repr_html_is_str(m):
    html = m._repr_html_()
    assert isinstance(html, str)


def test_valid_html(m):
    html = m._repr_html_()
    parts = html.split("><")
    assert len(parts) == 7
    assert parts[0].lstrip("<div ") == 'style="width:100%;"'
    assert (
        parts[1].lstrip("<div ")
        == 'style="position:relative;width:100%;height:0;padding-bottom:60%;"'
    )  # noqa
    assert "make this notebook trusted" in parts[2].lower()
    assert parts[3].startswith("iframe")
    assert parts[4] == "/iframe"
    assert parts[5] == "/div"
    assert parts[6] == "/div>"


def test__repr_png_no_image(m):
    png = m._repr_png_()
    assert png is None


def test__repr_png_is_bytes(m_png):
    png = m_png._repr_png_()
    assert isinstance(png, bytes)


def test_valid_png(m_png):
    png = m_png._repr_png_()
    img = PIL.Image.open(io.BytesIO(png))
    assert isinstance(img, PIL.PngImagePlugin.PngImageFile)


def test_valid_png_size(m_png):
    from folium.utilities import _parse_size

    w = h = 500
    m_png.width = _parse_size(w)
    m_png.height = _parse_size(h)
    png = m_png._repr_png_()
    img = PIL.Image.open(io.BytesIO(png))
    assert img.size == (w, h)


class PageDriver:
    """Webdriver stand-in whose screenshots are the page and the window size."""

    size = None

    def fullscreen_window(self):
        self.size = "fullscreen"

    def set_window_size(self, *size):
        self.size = size

    def execute_script(self, script, *args):
        return list(args) or "complete"

    def get(self, url):
        self.page = Path(url.removeprefix("file:///")).read_text(encoding="utf8")

    def find_element(self, by, value):
        return self

    @property
    def screenshot_as_png(self):
        return f"{self.size} {self.page}".encode()

    def quit(self):
        pass


def test_to_png_shows_changes_to_map(m):
    marker = folium.Marker([45, 7])
    assert marker.get_name().encode() not in m._to_png(driver=PageDriver())
    marker.add_to(m)
    assert marker.get_name().encode() in m._to_png(driver=PageDriver())


def test_to_png_uses_size_of_each_call(m):
    assert m._to_png(driver=PageDriver()).startswith(b"fullscreen")
    png = m._to_png(driver=PageDriver(), size=(300, 200))
    assert png.startswith(b"(300, 200)")
