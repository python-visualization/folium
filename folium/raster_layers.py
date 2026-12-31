"""
Wraps leaflet TileLayer, WmsTileLayer (TileLayer.WMS), ImageOverlay, and VideoOverlay

"""

from collections.abc import Callable
from typing import Any, Final, Literal

import xyzservices
from branca.element import Element, Figure, MacroElement

from folium.map import Layer
from folium.template import Template
from folium.utilities import (
    TypeBounds,
    TypeBoundsReturn,
    TypeJsonValue,
    camelize,
    get_bounds,
    image_to_url,
    mercator_transform,
    normalize_bounds_type,
    remove_empty,
    validate_locations,
)


def _with_api_key(
    provider: xyzservices.TileProvider, api_key: str
) -> xyzservices.TileProvider:
    """Return a copy of `provider` with its token placeholder set to `api_key`.

    Providers name their token field differently (``apikey``, ``accessToken``,
    ``subscriptionKey``, ...). Like ``TileProvider.requires_token``, we look for
    the field that holds an ``"<insert your ...>"`` placeholder and is used in
    the URL.
    """
    token_fields = [
        key
        for key, value in provider.items()
        if isinstance(value, str) and "<insert your" in value and key in provider.url
    ]
    if not token_fields:
        raise ValueError(
            f"Tile provider {provider.name!r} has no API key placeholder to fill: "
            "it either does not need a key or already has one."
        )
    return provider(**{key: api_key for key in token_fields})


# Leaflet loads tiles as images. Browsers can't send custom headers for images,
# so layers with the `headers` option fetch their tiles instead.
_FETCH_TILES_WITH_HEADERS: Final = """
    L.TileLayer.include({
        // WMS layers add options that aren't listed here to the URL of the tiles.
        options: {headers: null},
        createTile: (function(createTile) {
            return function(coords, done) {
                if (!this.options.headers) {
                    return createTile.call(this, coords, done);
                }
                const tile = document.createElement("img");
                const onError = (error) => this._tileOnError(done, tile, error);
                tile.alt = "";
                tile.addEventListener("error", onError);
                tile.addEventListener("load", () => {
                    URL.revokeObjectURL(tile.src);
                    done(null, tile);
                });
                fetch(this.getTileUrl(coords), {
                    headers: this.options.headers,
                    referrerPolicy: this.options.referrerPolicy || "",
                })
                    .then((response) => response.blob())
                    .then((blob) => {
                        // Leaflet has set the source of tiles that it removed.
                        if (!tile.src) tile.src = URL.createObjectURL(blob);
                    })
                    .catch(onError);
                return tile;
            };
        })(L.TileLayer.prototype.createTile),
    });
"""


def include_tile_headers(element: MacroElement, options: dict[str, Any]) -> None:
    """Make Leaflet send the headers in the `options` of a tile layer, if any.

    Call this before `element` renders the tile layer.
    """
    if not options.get("headers"):
        return
    figure = element.get_root()
    assert isinstance(
        figure, Figure
    ), "You cannot render this Element if it is not in a Figure."
    figure.script.add_child(
        Element(_FETCH_TILES_WITH_HEADERS), name="tile_layer_headers"
    )


class TileLayer(Layer):
    """
    Create a tile layer to append on a Map.

    Parameters
    ----------
    tiles: str or :class:`xyzservices.TileProvider`, default 'OpenStreetMap'
        Map tileset to use. Folium has built-in all tilesets
        available in the ``xyzservices`` package. For example, you can pass
        any of the following to the "tiles" keyword:

            - "OpenStreetMap"
            - "CartoDB Positron" (requires an API key, see ``api_key``)
            - "CartoDB Voyager" (requires an API key, see ``api_key``)

        Explore more provider names available in ``xyzservices`` here:
        https://leaflet-extras.github.io/leaflet-providers/preview/.

        You can also pass a custom tileset by passing a
        :class:`xyzservices.TileProvider` or a Leaflet-style
        URL to the tiles parameter: ``https://{s}.yourtiles.com/{z}/{x}/{y}.png``.
    api_key: str, optional
        API key or access token for tile providers that require one, such as
        CartoDB, Thunderforest or MapBox. It fills in the provider's token
        placeholder, whatever that provider calls it (``apikey``, ``accessToken``,
        ...). Only valid when ``tiles`` is an ``xyzservices`` provider or one of
        its names. For a custom URL, put the key in the URL itself.
    min_zoom: int, optional, default 0
        Minimum allowed zoom level for this tile layer. Filled by xyzservices by default.
    max_zoom: int, optional, default 18
        Maximum allowed zoom level for this tile layer. Filled by xyzservices by default.
    max_native_zoom: int, default None
        The highest zoom level at which the tile server can provide tiles.
        Filled by xyzservices by default.
        By setting max_zoom higher than max_native_zoom, you can zoom in
        past max_native_zoom, tiles will be autoscaled.
    attr: string, default None
        Map tile attribution; only required if passing custom tile URL.
    detect_retina: bool, default False
        If true and user is on a retina display, it will request four
        tiles of half the specified size and a bigger zoom level in place
        of one to utilize the high resolution.
    name : string, default None
        The name of the Layer, as it will appear in LayerControls
    overlay : bool, default False
        Adds the layer as an optional overlay (True) or the base layer (False).
    control : bool, default True
        Whether the Layer will be included in LayerControls.
    show: bool, default True
        Whether the layer will be shown on opening.
        When adding multiple base layers, use this parameter to select which one
        should be shown when opening the map, by not showing the others.
    subdomains: str or list of strings, optional
        Subdomains of the tile service. A string supplies one subdomain per
        character. If omitted, use the provider's subdomains or ``"abc"``.
    tms: bool, default False
        If true, inverses Y axis numbering for tiles (turn this on for TMS
        services).
    opacity: float, default 1
        Sets the opacity for the layer.
    headers: dict, optional
        HTTP headers to send with the requests for the tiles, for example
        ``{"Authorization": "Bearer <token>"}``. The tile server has to allow
        them in its response to a CORS preflight request.
        They are part of the HTML of the map, so anyone who has it can read them.
    **kwargs : additional keyword arguments
        Other keyword arguments are passed as options to the Leaflet tileLayer
        object.
    """

    _template = Template("""
        {% macro script(this, kwargs) %}
            var {{ this.get_name() }} = L.tileLayer(
                {{ this.tiles|tojson }},
                {{ this.options|with_url_placeholders(this.tiles)|tojavascript }}

            );
        {% endmacro %}
        """)

    tile_name: str
    tiles: str
    options: dict[str, Any]

    def __init__(
        self,
        tiles: str | xyzservices.TileProvider = "OpenStreetMap",
        min_zoom: int | None = None,
        max_zoom: int | None = None,
        max_native_zoom: int | None = None,
        attr: str | None = None,
        detect_retina: bool = False,
        name: str | None = None,
        overlay: bool = False,
        control: bool = True,
        show: bool = True,
        no_wrap: bool = False,
        subdomains: str | list[str] | None = None,
        tms: bool = False,
        opacity: float = 1,
        api_key: str | None = None,
        headers: dict[str, str] | None = None,
        **kwargs: TypeJsonValue,
    ):
        if isinstance(tiles, str):
            if tiles.lower() == "openstreetmap":
                tiles = "OpenStreetMap Mapnik"
                if name is None:
                    name = "openstreetmap"
            try:
                tiles = xyzservices.providers.query_name(tiles)
            except ValueError:
                # no match, likely a custom URL
                pass

        if api_key is not None:
            if not isinstance(tiles, xyzservices.TileProvider):
                raise ValueError(
                    "`api_key` can only be used with an xyzservices tile provider. "
                    "For a custom tile URL, include the key in the URL itself."
                )
            tiles = _with_api_key(tiles, api_key)

        if isinstance(tiles, xyzservices.TileProvider):
            attr = attr if attr else tiles.html_attribution  # type: ignore
            if min_zoom is None:
                min_zoom = tiles.get("min_zoom")
            provider_max_zoom = tiles.get("max_zoom")
            if max_zoom is None:
                max_zoom = provider_max_zoom
            elif max_native_zoom is None and provider_max_zoom is not None:
                max_native_zoom = min(max_zoom, provider_max_zoom)
            if subdomains is None:
                subdomains = tiles.get("subdomains")
            given = {camelize(key) for key in kwargs}
            if "tileSize" in tiles and not given & {"tileSize", "zoomOffset"}:
                # The size and the offset only place tiles correctly together.
                zoom_offset = tiles.get("zoomOffset", 0)
                kwargs = {
                    "tileSize": tiles["tileSize"],
                    "zoomOffset": zoom_offset,
                    # There are no tiles below zoom 0.
                    "minNativeZoom": -zoom_offset,
                    **kwargs,
                }
            if name is None:
                name = tiles.name.replace(".", "").lower()
            tiles = tiles.build_url(fill_subdomain=False, scale_factor="{r}")  # type: ignore

        self.tile_name = (
            name if name is not None else "".join(tiles.lower().strip().split())
        )
        super().__init__(
            name=self.tile_name, overlay=overlay, control=control, show=show
        )
        self._name = "TileLayer"

        self.tiles = tiles
        if not attr:
            raise ValueError("Custom tiles must have an attribution.")

        if max_zoom is None:
            max_zoom = 18
        self.options = remove_empty(
            min_zoom=0 if min_zoom is None else min_zoom,
            max_zoom=max_zoom,
            max_native_zoom=max_zoom if max_native_zoom is None else max_native_zoom,
            no_wrap=no_wrap,
            attribution=attr,
            subdomains="abc" if subdomains is None else subdomains,
            detect_retina=detect_retina,
            tms=tms,
            opacity=opacity,
            # Pairs, because the keys of a dict get camelized.
            headers=list(headers.items()) if headers else None,
            **kwargs,
        )

    def render(self, **kwargs: Any) -> None:  # type: ignore[override]
        include_tile_headers(self, self.options)
        super().render(**kwargs)


# The options of L.tileLayer.wms that have more than one word in their name.
_LEAFLET_WMS_OPTIONS: Final = {
    "bubblingMouseEvents",
    "className",
    "crossOrigin",
    "detectRetina",
    "errorTileUrl",
    "keepBuffer",
    "maxNativeZoom",
    "maxZoom",
    "minNativeZoom",
    "minZoom",
    "noWrap",
    "referrerPolicy",
    "tileSize",
    "updateInterval",
    "updateWhenIdle",
    "updateWhenZooming",
    "zIndex",
    "zoomOffset",
    "zoomReverse",
}


def _wms_option_name(key: str) -> str:
    """Camelize the options of Leaflet, but not the parameters of the request."""
    option = camelize(key)
    return option if option in _LEAFLET_WMS_OPTIONS else key


class WmsTileLayer(Layer):
    """
    Creates a Web Map Service (WMS) layer.

    Parameters
    ----------
    url : str
        The url of the WMS server.
    layers : str
        Comma-separated list of WMS layers to show.
    styles : str, optional
        Comma-separated list of WMS styles.
    fmt : str, default 'image/jpeg'
        The format of the service output. Ex: 'image/png'
    transparent: bool, default False
        Whether the layer shall allow transparency.
    version : str, default '1.1.1'
        Version of the WMS service to use.
    attr : str, default ''
        The attribution of the service.
        Will be displayed in the bottom right corner.
    name : string, optional
        The name of the Layer, as it will appear in LayerControls
    overlay : bool, default True
        Adds the layer as an optional overlay (True) or the base layer (False).
    control : bool, default True
        Whether the Layer will be included in LayerControls.
    show: bool, default True
        Whether the layer will be shown on opening.
    headers: dict, optional
        HTTP headers to send with the requests for the tiles. See
        :class:`TileLayer`.
    **kwargs : additional keyword arguments
        Passed through to the underlying tileLayer.wms object and can be used
        for setting extra tileLayer.wms parameters or as extra parameters in
        the WMS request. The request uses the names of extra parameters, like
        `cql_filter` or `sld_body`, as you write them.

    See https://leafletjs.com/reference-1.9.4.html#tilelayer-wms
    """

    _template = Template("""
        {% macro script(this, kwargs) %}
            var {{ this.get_name() }} = L.tileLayer.wms(
                {{ this.url|tojson }},
                {{ this.options|tojson }}
            );
        {% endmacro %}
        """)  # noqa

    url: str
    options: dict[str, Any]

    def __init__(
        self,
        url: str,
        layers: str,
        styles: str = "",
        fmt: str = "image/jpeg",
        transparent: bool = False,
        version: str = "1.1.1",
        attr: str = "",
        name: str | None = None,
        overlay: bool = True,
        control: bool = True,
        show: bool = True,
        headers: dict[str, str] | None = None,
        **kwargs: TypeJsonValue,
    ):
        super().__init__(name=name, overlay=overlay, control=control, show=show)
        self._name = "WmsTileLayer"
        self.url = url
        kwargs["format"] = fmt
        # leave out an empty filter
        if not kwargs.get("cql_filter"):
            kwargs.pop("cql_filter", None)
        self.options = remove_empty(
            layers=layers,
            styles=styles,
            transparent=transparent,
            version=version,
            attribution=attr,
            headers=headers or None,
            **{_wms_option_name(key): value for key, value in kwargs.items()},
        )

    def render(self, **kwargs: Any) -> None:  # type: ignore[override]
        include_tile_headers(self, self.options)
        super().render(**kwargs)


def _validate_image_corners(corners: TypeBounds) -> list[list[float]]:
    """Require four distinct points forming a convex quadrilateral in order."""
    points = validate_locations(corners)
    if len(points) != 4:
        raise ValueError("Expected four image corners.")

    # All four turns must have the same sign. A zero turn is a collapsed edge.
    turns = []
    for i in range(4):
        (ax, ay), (bx, by), (cx, cy) = points[i - 2], points[i - 1], points[i]
        turns.append((bx - ax) * (cy - by) - (by - ay) * (cx - bx))
    if not (min(turns) > 0 or max(turns) < 0):
        raise ValueError("Image corners must form a convex quadrilateral in order.")
    return points


# Keep Leaflet's standard image loading, interactivity, and layer lifecycle.
# Only the placement of the image and its animated zoom need to change.
_CORNER_IMAGE_OVERLAY = """
    var FoliumCornerImageOverlay = L.ImageOverlay.extend({
        initialize: function(url, corners, options) {
            L.ImageOverlay.prototype.initialize.call(this, url, corners, options);
            this._corners = corners;
        },

        _reset: function() {
            const map = this._map;
            const image = this.getElement();
            const [a, b, c, d] = this._corners.map(p => map.project(p));
            const u = b.subtract(a), v = d.subtract(a);
            const bc = b.subtract(c), dc = d.subtract(c);
            const cross = (p, q) => p.x * q.y - p.y * q.x;

            // Solve for the perspective terms of the unit square to quad map.
            // The fourth vertex fixes the denominator 1 + g*x + h*y.
            const det = cross(bc, dc);
            const delta = c.subtract(d).subtract(u);
            const g = cross(delta, dc) / det;
            const h = cross(bc, delta) / det;

            // Projection can collapse otherwise distinct corners near the poles.
            if (!Number.isFinite(g + h) || g <= -1 || h <= -1 || g + h <= -1) {
                throw new Error("Image corners must remain convex after projection.");
            }

            const w = Math.max(1, Math.round(a.distanceTo(b)));
            const height = Math.max(1, Math.round(a.distanceTo(d)));
            image.style.width = w + "px";
            image.style.height = height + "px";
            image.style.transformOrigin = "0 0";
            this._warp = " matrix3d(" + [
                u.x * (1 + g) / w, u.y * (1 + g) / w, 0, g / w,
                v.x * (1 + h) / height, v.y * (1 + h) / height, 0, h / height,
                0, 0, 1, 0,
                0, 0, 0, 1
            ].join(",") + ")";
            this._place(a.subtract(map.getPixelOrigin()), 1);
        },

        _place: function(offset, scale) {
            const image = this.getElement();
            L.DomUtil.setTransform(image, offset, scale);
            image.style.transform += this._warp;
        },

        _animateZoom: function(e) {
            const map = this._map;
            const offset = map._latLngToNewLayerPoint(this._corners[0], e.zoom, e.center);
            this._place(offset, map.getZoomScale(e.zoom));
        }
    });
"""


class ImageOverlay(Layer):
    """
    Used to load and display a single image over specific bounds of
    the map, implements ILayer interface.

    Parameters
    ----------
    image: string, pathlib.Path or array-like object
        The data to overlay as an image.

        * If string or Path is a path to an image file, its content will be
          converted and embedded.
        * If string is a URL, it will be linked.
        * Otherwise a string will be assumed to be JSON and embedded.
        * If array-like, it will be converted to PNG base64 string and embedded.
    bounds: list/tuple of list/tuple of float, optional
        Image bounds on the map in the form
        [[lat_min, lon_min], [lat_max, lon_max]]. Supply either bounds or corners.
    corners: list/tuple of four (lat, lon) pairs, optional
        Map the image's top left, top right, bottom right, and bottom left
        corners to these positions, in that order. They must form a convex
        quadrilateral, including after projection. Cannot be combined with
        mercator_project.
    opacity: float, default Leaflet's default (1.0)
    alt: string, default Leaflet's default ('')
    origin: ['upper' | 'lower'], optional, default 'upper'
        Place the [0,0] index of the array in the upper left or
        lower left corner of the axes.
    colormap: callable, used only for `mono` image.
        Function of the form [x -> (r,g,b)] or [x -> (r,g,b,a)]
        for transforming a mono image into RGB.
        It must output iterables of length 3 or 4,
        with values between 0 and 1.
        Hint: you can use colormaps from `matplotlib.cm`.
    mercator_project: bool, default False.
        Used only for array-like image.  Transforms the data to
        project (longitude, latitude) coordinates to the Mercator projection.
        Beware that this will only work if `image` is an array-like object.
        Note that if used the image will be clipped beyond latitude -85 and 85.
    mercator_resampling: ['linear' | 'nearest'], default 'linear'
        Resampling method passed to :func:`folium.utilities.mercator_transform`
        when `mercator_project=True`. Use 'nearest' to preserve discrete or
        categorical raster values without interpolation.
    pixelated: bool, default True
        Sharp sharp/crips (True) or aliased corners (False).
    name : string, default None
        The name of the Layer, as it will appear in LayerControls
    overlay : bool, default True
        Adds the layer as an optional overlay (True) or the base layer (False).
    control : bool, default True
        Whether the Layer will be included in LayerControls.
    show: bool, default True
        Whether the layer will be shown on opening.

    See https://leafletjs.com/reference-1.9.4.html#imageoverlay for more
    options.

    """

    _template = Template("""
        {% macro header(this, kwargs) %}
            {% if this.pixelated %}
                <style>
                    .leaflet-image-layer.folium-pixelated {
                        /* old android/safari*/
                        image-rendering: -webkit-optimize-contrast;
                        image-rendering: crisp-edges; /* safari */
                        image-rendering: pixelated; /* chrome */
                        image-rendering: -moz-crisp-edges; /* firefox */
                        image-rendering: -o-crisp-edges; /* opera */
                        -ms-interpolation-mode: nearest-neighbor; /* ie */
                    }
                </style>
            {% endif %}
        {% endmacro %}

        {% macro script(this, kwargs) %}
            {% if this.corners is not none %}
            var {{ this.get_name() }} = new FoliumCornerImageOverlay(
            {% else %}
            var {{ this.get_name() }} = L.imageOverlay(
            {% endif %}
                {{ this.url|tojson }},
                {{ this.bounds|tojson }},
                {{ this.options|tojavascript }}
            );
        {% endmacro %}
        """)

    bounds: TypeBounds
    options: dict[str, Any]
    pixelated: bool
    url: str

    def __init__(
        self,
        image: Any,
        bounds: TypeBounds | None = None,
        origin: str = "upper",
        colormap: Callable | None = None,
        mercator_project: bool = False,
        pixelated: bool = True,
        name: str | None = None,
        overlay: bool = True,
        control: bool = True,
        show: bool = True,
        *,
        mercator_resampling: Literal["linear", "nearest"] = "linear",
        corners: TypeBounds | None = None,
        **kwargs: TypeJsonValue,
    ):
        if origin not in ("upper", "lower"):
            raise ValueError(
                f"Invalid origin: {origin!r}. Expected 'upper' or 'lower'."
            )
        super().__init__(name=name, overlay=overlay, control=control, show=show)
        self._name = "ImageOverlay"
        self.corners = None
        if corners is not None:
            if bounds is not None:
                raise ValueError("Pass either bounds or corners, not both.")
            if mercator_project:
                raise ValueError("mercator_project cannot be used with corners.")
            self.corners = _validate_image_corners(corners)
            bounds = self.corners
        elif bounds is None:
            raise ValueError("Pass either bounds or corners.")
        self.bounds = bounds
        self.options = remove_empty(**kwargs)
        self.pixelated = pixelated
        if pixelated:
            # Scope the CSS to this overlay, preserving any user-supplied classes.
            key = "className" if "className" in self.options else "class_name"
            self.options[key] = f"{self.options.get(key, '')} folium-pixelated".strip()
        if mercator_project:
            image = mercator_transform(
                image,
                (
                    min(bounds[0][0], bounds[1][0]),
                    max(bounds[0][0], bounds[1][0]),
                ),
                origin=origin,
                resampling=mercator_resampling,
            )

        self.url = image_to_url(image, origin=origin, colormap=colormap)

    def render(self, **kwargs: Any) -> None:  # type: ignore[override]
        """Include the projected overlay class once per figure when needed."""
        if self.corners is not None:
            figure = self.get_root()
            assert isinstance(figure, Figure)
            figure.script.add_child(
                Element(_CORNER_IMAGE_OVERLAY), name="folium_corner_image_overlay"
            )
        super().render(**kwargs)

    def _get_self_bounds(self) -> TypeBoundsReturn:
        """
        Computes the bounds of the object itself (not including it's children)
        in the form [[lat_min, lon_min], [lat_max, lon_max]].

        """
        return get_bounds(normalize_bounds_type(self.bounds))


class VideoOverlay(Layer):
    """
    Used to load and display a video over the map.

    Parameters
    ----------
    video_url: str
        URL of the video
    bounds: list/tuple of list/tuple of float
        Video bounds on the map in the form
         [[lat_min, lon_min], [lat_max, lon_max]]
    autoplay: bool, default True
    loop: bool, default True
    name : string, default None
        The name of the Layer, as it will appear in LayerControls
    overlay : bool, default True
        Adds the layer as an optional overlay (True) or the base layer (False).
    control : bool, default True
        Whether the Layer will be included in LayerControls.
    show: bool, default True
        Whether the layer will be shown on opening.
    **kwargs:
        Other valid (possibly inherited) options. See:
        https://leafletjs.com/reference-1.9.4.html#videooverlay

    """

    _template = Template("""
        {% macro script(this, kwargs) %}
            var {{ this.get_name() }} = L.videoOverlay(
                {{ this.video_url|tojson }},
                {{ this.bounds|tojson }},
                {{ this.options|tojavascript }}
            );
        {% endmacro %}
        """)

    video_url: str
    bounds: TypeBounds
    options: dict[str, Any]

    def __init__(
        self,
        video_url: str,
        bounds: TypeBounds,
        autoplay: bool = True,
        loop: bool = True,
        name: str | None = None,
        overlay: bool = True,
        control: bool = True,
        show: bool = True,
        **kwargs: TypeJsonValue,
    ):
        super().__init__(name=name, overlay=overlay, control=control, show=show)
        self._name = "VideoOverlay"
        self.video_url = video_url

        self.bounds = bounds
        self.options = remove_empty(autoplay=autoplay, loop=loop, **kwargs)

    def _get_self_bounds(self) -> TypeBoundsReturn:
        """
        Computes the bounds of the object itself (not including it's children)
        in the form [[lat_min, lon_min], [lat_max, lon_max]]

        """
        return get_bounds(normalize_bounds_type(self.bounds))
