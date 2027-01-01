import base64
import collections
import copy
import json
import math
import numbers
import os
import re
import tempfile
import uuid
from collections.abc import Callable, Iterable, Iterator, Sequence
from contextlib import contextmanager
from typing import TYPE_CHECKING, Any, Literal, TypeAlias, TypeVar, cast
from urllib.parse import urlparse, uses_netloc, uses_params, uses_relative

import numpy as np
from branca.element import Div, Element, Figure

# import here for backwards compatibility
from branca.utilities import (  # noqa F401
    _locations_mirror,
    _parse_size,
    none_max,
    none_min,
    write_png,
)

try:
    import pandas as pd
except ImportError:
    pd = None

if TYPE_CHECKING:
    from .features import Popup


_T = TypeVar("_T")

TypeLine: TypeAlias = Iterable[Sequence[float]]
TypeMultiLine: TypeAlias = TypeLine | Iterable[TypeLine]

TypeJsonValueNoNone: TypeAlias = str | float | bool | Sequence | dict
TypeJsonValue: TypeAlias = TypeJsonValueNoNone | None

TypePathOptions: TypeAlias = bool | str | float | None

TypeBounds: TypeAlias = Sequence[Sequence[float]]
TypeBoundsReturn: TypeAlias = list[list[float | None]]

TypeContainer: TypeAlias = "Figure | Div | Popup"
TypePosition: TypeAlias = Literal["bottomright", "bottomleft", "topright", "topleft"]


_VALID_URLS = set(uses_relative + uses_netloc + uses_params)
_VALID_URLS.discard("")
_VALID_URLS.add("data")


def validate_location(location: Sequence[float]) -> list[float]:
    """Validate a single lat/lon coordinate pair and convert to a list

    Validate that location:
    * is a sized variable
    * with size 2
    * allows indexing (i.e. has an ordering)
    * where both values are floats (or convertible to float)
    * and both values are finite
    """
    if isinstance(location, np.ndarray) or (
        pd is not None and isinstance(location, pd.DataFrame)
    ):
        location = np.squeeze(location).tolist()
    elif pd is not None and isinstance(location, pd.Series):
        location = location.tolist()
    if isinstance(location, (str, bytes)):
        raise TypeError("Expected a (lat, lon) pair, got a single string or bytes.")
    if not hasattr(location, "__len__"):
        raise TypeError(
            "Location should be a sized variable, "
            "for example a list or a tuple, instead got "
            f"{location!r} of type {type(location)}."
        )
    if len(location) != 2:
        raise ValueError(
            "Expected two (lat, lon) values for location, "
            f"instead got: {location!r}."
        )
    try:
        coords = (location[0], location[1])
    except (TypeError, KeyError):
        raise TypeError(
            "Location should support indexing, like a list or "
            f"a tuple does, instead got {location!r} of type {type(location)}."
        )
    for coord in coords:
        try:
            float(coord)
        except (TypeError, ValueError):
            raise ValueError(
                "Location should consist of two numerical values, "
                f"but {coord!r} of type {type(coord)} is not convertible to float."
            )
        if not math.isfinite(float(coord)):
            raise ValueError("Location values must be finite.")
    return [float(x) for x in coords]


def _validate_locations_basics(locations: TypeMultiLine) -> None:
    """Helper function that does basic validation of line and multi-line types."""
    try:
        iter(locations)
    except TypeError:
        raise TypeError(
            "Locations should be an iterable with coordinate pairs,"
            f" but instead got {locations!r}."
        )
    try:
        next(iter(locations))
    except StopIteration:
        raise ValueError("Locations is empty.")


def validate_locations(locations: TypeLine) -> list[list[float]]:
    """Validate an iterable with lat/lon coordinate pairs."""
    locations = if_pandas_df_convert_to_numpy(locations)
    if isinstance(locations, Iterator):
        locations = list(locations)
    _validate_locations_basics(locations)
    return [validate_location(coord_pair) for coord_pair in locations]


def validate_multi_locations(
    locations: TypeMultiLine,
) -> list[list[float]] | list[list[list[float]]]:
    """Validate an iterable with possibly nested lists of coordinate pairs."""
    locations = if_pandas_df_convert_to_numpy(locations)
    if isinstance(locations, Iterator):
        locations = list(locations)
    _validate_locations_basics(locations)
    # Keep the nesting check below from consuming a point from an inner iterator.
    if isinstance(next(iter(locations)), Iterator):
        locations = [list(line) for line in locations]
    # A numeric string is a single coordinate, even though it is iterable.
    first = next(iter(next(iter(locations))), None)
    if isinstance(first, Iterable) and not isinstance(first, (str, bytes)):
        return [validate_multi_locations(lst) for lst in locations]  # type: ignore
    return [
        validate_location(list(point) if isinstance(point, Iterator) else point)
        for point in cast(TypeLine, locations)
    ]


def missing_to_nan(value: Any) -> Any:
    """Replace `None` and `pandas.NA` with NaN, so numpy can handle the value."""
    if value is None or (pd is not None and value is pd.NA):
        return math.nan
    return value


def if_pandas_df_convert_to_numpy(obj: Any) -> Any:
    """Return a Numpy array from a Pandas dataframe.

    Iterating over a DataFrame has weird side effects, such as the first
    row being the column names. Converting to Numpy is more safe.
    """
    if pd is not None and isinstance(obj, pd.DataFrame):
        return obj.values
    else:
        return obj


def image_to_url(
    image: Any,
    colormap: Callable | None = None,
    origin: str = "upper",
) -> str:
    """
    Infers the type of an image argument and transforms it into a URL.

    Parameters
    ----------
    image: string, pathlib.Path or array-like object
        *  If string or Path is a path to an image file, its content will be
           converted and embedded in the output URL.
        *  If string is a URL, it will be linked in the output URL.
        *  Otherwise a string will be assumed to be JSON and embedded in the
           output URL.
        *  If array-like, it will be converted to PNG base64 string and embedded in the
           output URL.
    origin: ['upper' | 'lower'], optional, default 'upper'
        Place the [0, 0] index of the array in the upper left or
        lower left corner of the axes.
    colormap: callable, used only for `mono` image.
        Function of the form [x -> (r,g,b)] or [x -> (r,g,b,a)]
        for transforming a mono image into RGB.
        It must output iterables of length 3 or 4, with values between
        0. and 1.  You can use colormaps from `matplotlib.cm`.

    """
    if isinstance(image, os.PathLike):
        image = os.fspath(image)
    if isinstance(image, str) and not _is_url(image):
        fileformat = os.path.splitext(image)[-1][1:]
        if fileformat.lower() == "svg":
            fileformat = "svg+xml"
        with open(image, "rb") as f:
            img = f.read()
        b64encoded = base64.b64encode(img).decode("utf-8")
        url = f"data:image/{fileformat};base64,{b64encoded}"
    elif not isinstance(image, str):
        img = write_png(image, origin=origin, colormap=colormap)
        b64encoded = base64.b64encode(img).decode("utf-8")
        url = f"data:image/png;base64,{b64encoded}"
    else:
        # Round-trip to ensure a nice formatted json.
        url = json.loads(json.dumps(image))
    return url.replace("\n", " ")


def _is_url(url: str) -> bool:
    """Check to see if `url` has a valid protocol."""
    try:
        return urlparse(url).scheme in _VALID_URLS
    except Exception:
        return False


def mercator_transform(
    data: Any,
    lat_bounds: tuple[float, float],
    origin: str = "upper",
    height_out: int | None = None,
    resampling: Literal["linear", "nearest"] = "linear",
) -> np.ndarray:
    """
    Transforms an image computed in (longitude,latitude) coordinates into
    the a Mercator projection image.

    Parameters
    ----------

    data: numpy array or equivalent list-like object.
        Must be NxM (mono), NxMx3 (RGB) or NxMx4 (RGBA)
        The mask of a mono masked array is transformed as well.

    lat_bounds : length 2 tuple
        Minimal and maximal value of the latitude of the image.
        Bounds must be between -85.051128779806589 and 85.051128779806589
        otherwise the image will be clipped to that range.
        The clipped interval must have a positive height.

    origin : ['upper' | 'lower'], optional, default 'upper'
        Place the [0,0] index of the array in the upper left or lower left
        corner of the axes.

    height_out : int, default None
        The expected height of the output.
        If None, the height of the input is used.

    resampling : ['linear' | 'nearest'], optional, default 'linear'
        Resampling method used when projecting rows to Web Mercator.
        Use 'nearest' to preserve discrete or categorical values without
        interpolating between adjacent rows.

    See https://en.wikipedia.org/wiki/Web_Mercator for more details.

    """
    if resampling not in ("linear", "nearest"):
        raise ValueError(
            f"Invalid resampling method: {resampling!r}. Expected 'linear' or 'nearest'."
        )

    def mercator(x):
        return np.arcsinh(np.tan(x * np.pi / 180.0)) * 180.0 / np.pi

    array = np.atleast_3d(data).copy()
    height, width, nblayers = array.shape

    lat_min = max(lat_bounds[0], -85.051128779806589)
    lat_max = min(lat_bounds[1], 85.051128779806589)
    if not lat_min < lat_max:
        raise ValueError(
            "Latitude bounds must span a non-empty interval within Web Mercator."
        )
    if height_out is None:
        height_out = height

    # Eventually flip the image
    if origin == "upper":
        array = array[::-1, :, :]

    # The input rows span the full lat_bounds; only the output is clipped.
    lats = lat_bounds[0] + np.linspace(0.5 / height, 1.0 - 0.5 / height, height) * (
        lat_bounds[1] - lat_bounds[0]
    )
    latslats = mercator(lat_min) + np.linspace(
        0.5 / height_out, 1.0 - 0.5 / height_out, height_out
    ) * (mercator(lat_max) - mercator(lat_min))

    # Masked pixels are only supported in mono images, see `write_png`.
    masked = nblayers == 1 and np.ma.is_masked(array)
    mask = np.ma.getmaskarray(array) if masked else np.zeros(array.shape, bool)
    array = np.ma.getdata(array)

    # Project the row boundaries: halfway between projected centers is not
    # generally the projection of the boundary between two source pixels.
    edges = np.linspace(*lat_bounds, height + 1)[1:-1]
    closest = np.searchsorted(mercator(edges), latslats)
    out: np.ndarray
    if resampling == "nearest":
        out = array[closest, :, :]
    else:
        y_in = mercator(lats)
        out = np.zeros((height_out, width, nblayers))
        for i in range(width):
            for j in range(nblayers):
                # Leave out masked values, otherwise they affect the pixels next to them.
                valid = ~mask[:, i, j]
                if valid.any():
                    out[:, i, j] = np.interp(latslats, y_in[valid], array[valid, i, j])

        # Keep integer images (e.g. uint8 RGBA) in their original dtype, otherwise
        # write_png treats them as float data and rescales each channel.
        if np.issubdtype(array.dtype, np.integer):
            out = np.round(out).astype(array.dtype)

    if masked:
        # Mask each output row where the closest input row is masked.
        out = np.ma.masked_array(out, mask=mask[closest])

    # Eventually flip the image.
    if origin == "upper":
        out = out[::-1, :, :]
    return out


def iter_coords(obj: Any) -> Iterator[tuple[float, ...]]:
    """
    Returns all the coordinate tuples from a geometry or feature.

    """
    if isinstance(obj, (tuple, list, np.ndarray)):
        coords = obj
    elif "features" in obj:
        coords = obj["features"]
    elif "geometry" in obj:
        coords = [obj["geometry"]] if obj["geometry"] else []
    elif "geometries" in obj:
        coords = obj["geometries"]
    else:
        coords = obj.get("coordinates", [])
    for coord in coords:
        if isinstance(coord, numbers.Real):
            if isinstance(coords, np.ndarray):
                coords = coords.tolist()
            yield tuple(coords)
            break
        else:
            yield from iter_coords(coord)


def get_bounds(
    locations: Any,
    lonlat: bool = False,
) -> list[list[float | None]]:
    """
    Computes the bounds of the object in the form
    [[lat_min, lon_min], [lat_max, lon_max]]

    """
    bounds: list[list[float | None]] = [[None, None], [None, None]]
    for point in iter_coords(locations):
        bounds = [
            [
                none_min(bounds[0][0], point[0]),
                none_min(bounds[0][1], point[1]),
            ],
            [
                none_max(bounds[1][0], point[0]),
                none_max(bounds[1][1], point[1]),
            ],
        ]
    if lonlat:
        bounds = _locations_mirror(bounds)
    return bounds


def normalize_bounds_type(bounds: TypeBounds) -> TypeBoundsReturn:
    return [[float(x) if x is not None else None for x in y] for y in bounds]


def camelize(key: str) -> str:
    """Convert a python_style_variable_name to lowerCamelCase.

    Examples
    --------
    >>> camelize("variable_name")
    'variableName'
    >>> camelize("variableName")
    'variableName'
    """
    return "".join(x.capitalize() if i > 0 else x for i, x in enumerate(key.split("_")))


def compare_rendered(obj1: str, obj2: str) -> bool:
    """
    Return True/False if the normalized rendered version of
    two folium map objects are the equal or not.

    """
    return normalize(obj1) == normalize(obj2)


def normalize(rendered: str) -> str:
    """Return the input string without non-functional spaces or newlines."""
    out = "".join([line.strip() for line in rendered.splitlines() if line.strip()])
    out = out.replace(", ", ",")
    return out


@contextmanager
def temp_html_filepath(data: str) -> Iterator[str]:
    """Yields the path of a temporary HTML file containing data."""
    filepath = ""
    try:
        fid, filepath = tempfile.mkstemp(suffix=".html", prefix="folium_")
        os.write(fid, data.encode("utf8") if isinstance(data, str) else data)
        os.close(fid)
        yield filepath
    finally:
        if os.path.isfile(filepath):
            os.remove(filepath)


def deep_copy(
    item_original: Element, copies: dict[Element, Element] | None = None
) -> Element:
    """Return a recursive deep-copy of item where each copy has a new ID.

    Attributes that refer to an element in `copies`, which maps originals to
    their copies, are changed to refer to the copy. This includes elements in
    lists and dictionaries, and in the parameters of a JsCode object. Pass the
    same dictionary when copying items that refer to each other, such as a
    plugin and its layer.
    """
    if copies is None:
        copies = {}
    item = copy.copy(item_original)
    item._id = uuid.uuid4().hex
    copies[item_original] = item
    if hasattr(item, "_children") and len(item._children) > 0:
        children_new = collections.OrderedDict()
        for subitem_original in item._children.values():
            subitem = deep_copy(subitem_original, copies)
            subitem._parent = item
            children_new[subitem.get_name()] = subitem
        item._children = children_new
        # Children such as a chart in a popup write their content in these when
        # rendered. The copied children write their own, so leave that content out.
        names = {child.get_name() for child in item_original._children.values()}
        for key in ("header", "html", "script"):
            content = getattr(item, key, None)
            if isinstance(content, Element):
                content = copy.copy(content)
                content._parent = item
                content._children = collections.OrderedDict(
                    (k, v) for k, v in content._children.items() if k not in names
                )
                setattr(item, key, content)
    for key, value in vars(item).items():
        setattr(item, key, _refer_to_copies(value, copies))
    return item


def _refer_to_copies(value: Any, copies: dict[Element, Element]) -> Any:
    """Return value with the elements in it replaced by their copies.

    A value that has no copied elements in it is returned as is.
    """
    if isinstance(value, Element):
        return copies.get(value, value)
    if isinstance(value, JsCode):
        params = _refer_to_copies(value.params, copies)
        return value if params is value.params else JsCode(value._template, **params)
    if type(value) is dict:
        new_dict = {k: _refer_to_copies(v, copies) for k, v in value.items()}
        changed = any(new_dict[k] is not v for k, v in value.items())
        return new_dict if changed else value
    if type(value) in (list, tuple):
        new_list = [_refer_to_copies(v, copies) for v in value]
        changed = any(new is not v for new, v in zip(new_list, value))
        return type(value)(new_list) if changed else value
    return value


def get_obj_in_upper_tree(element: Element, cls: type) -> Element:
    """Return the first object in the parent tree of class `cls`."""
    parent = element._parent
    if parent is None:
        raise ValueError(f"The top of the tree was reached without finding a {cls}")
    if not isinstance(parent, cls):
        return get_obj_in_upper_tree(parent, cls)
    return parent  # type: ignore


def parse_options(**kwargs: _T | None) -> dict[str, _T]:
    """Return a dict with lower-camelcase keys and non-None values.."""
    return {camelize(key): value for key, value in kwargs.items() if value is not None}


def remove_empty(**kwargs: _T | None) -> dict[str, _T]:
    """Return a dict without None values."""
    return {key: value for key, value in kwargs.items() if value is not None}


def escape_backticks(text: str, interpolate: bool = False) -> str:
    """Escape text so it can be placed inside a JS template literal.

    Backslashes, backticks and ``${`` are escaped, so the text is kept as-is
    instead of ending the literal or being evaluated as an interpolation.
    ``</script`` is escaped too, since it would end the script element that
    holds the literal.
    Pass ``interpolate=True`` to leave ``${...}`` untouched, for templates
    that are meant to fill in JS variables.
    """
    text = text.replace("\\", "\\\\").replace("`", "\\`")
    text = re.sub("</(?=script)", r"<\\/", text, flags=re.IGNORECASE)
    if not interpolate:
        text = text.replace("${", "\\${")
    return text


def escape_double_quotes(text: str) -> str:
    return text.replace('"', r"\"")


def javascript_identifier_path_to_array_notation(path: str) -> str:
    """Convert a path like obj1.obj2 to array notation: ["obj1"]["obj2"].

    Each part is encoded as a JSON string, so backslashes, quotes and
    control characters in a key are escaped instead of being read as
    Javascript escapes or ending the string. ``</`` is escaped as well,
    so a key cannot close the script element the notation is rendered in.
    """
    parts = []
    for part in path.split("."):
        encoded = json.dumps(part, ensure_ascii=False).replace("</", "<\\/")
        parts.append(f"[{encoded}]")
    return "".join(parts)


def get_and_assert_figure_root(obj: Element) -> Figure:
    """Return the root element of the tree and assert it's a Figure."""
    figure = obj.get_root()
    assert isinstance(
        figure, Figure
    ), "You cannot render this Element if it is not in a Figure."
    return figure


class JsCode:
    """Wrapper around Javascript code.

    Parameters
    ----------
    js_code: str or JsCode
        The Javascript code. It may contain ``%(name)s`` placeholders that are
        filled in with the keyword arguments.
    **params:
        Values for the placeholders in `js_code`. A folium (or branca) element
        is replaced by its Javascript variable name, a JsCode object by its
        code, and any other value is formatted with the ``%`` operator.
        The placeholders are filled in when the code is rendered.

    When parameters are given, a literal ``%`` in the code must be written as
    ``%%``. Without parameters the code is used as is.

    Examples
    --------
    >>> m = folium.Map()
    >>> marker = folium.Marker([45, -30]).add_to(m)
    >>> handler = JsCode(
    ...     '''
    ...     function(e) {
    ...         %(marker)s.openPopup();
    ...     }
    ... ''',
    ...     marker=marker,
    ... )
    """

    def __init__(self, js_code: "str | JsCode", **params: Any):
        if isinstance(js_code, JsCode):
            self._template: str = js_code._template
            self.params: dict[str, Any] = {**js_code.params, **params}
        else:
            self._template = js_code
            self.params = params

    @property
    def js_code(self) -> str:
        if not self.params:
            return self._template
        return self._template % {
            key: self._resolve(value) for key, value in self.params.items()
        }

    @js_code.setter
    def js_code(self, value: str) -> None:
        self._template = value

    @staticmethod
    def _resolve(value: Any) -> Any:
        if isinstance(value, JsCode):
            return value.js_code
        if isinstance(value, Element):
            return value.get_name()
        return value

    def __str__(self):
        return self.js_code


def parse_font_size(value: str | int | float) -> str:
    """Parse a font size value, if number set as px"""
    if isinstance(value, bool) or (
        isinstance(value, int | float) and not math.isfinite(value)
    ):
        raise ValueError("The font size must be expressed in rem, em, or px.")
    if isinstance(value, int | float):
        if value < 0:
            raise ValueError("The font size must be expressed in rem, em, or px.")
        return f"{value}px"

    # CSS units are case-insensitive and may be surrounded by whitespace,
    # but the size itself must be a non-negative number.
    match = re.fullmatch(
        r"\s*(\d+(?:\.\d*)?|\.\d+)(rem|em|px)\s*", value, flags=re.IGNORECASE
    )
    if match is None:
        raise ValueError("The font size must be expressed in rem, em, or px.")
    return f"{match.group(1)}{match.group(2).lower()}"
