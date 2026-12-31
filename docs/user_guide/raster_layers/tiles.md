## Tiles

### Built-in tilesets

```{code-cell} ipython3
import folium


lon, lat = -38.625, -12.875

zoom_start = 8
```

```{code-cell} ipython3
folium.Map(location=[lat, lon], tiles="OpenStreetMap", zoom_start=zoom_start)
```

```{code-cell} ipython3
folium.Map(location=[lat, lon], tiles="OpenStreetMap.HOT", zoom_start=zoom_start)
```

CARTO basemaps such as `CartoDB Positron`, `CartoDB Dark Matter` and `CartoDB Voyager`
require a [free API key](https://carto.com/basemaps/apikey/). Replace `YOUR_KEY` with
your key and pass it to `TileLayer` when using a built-in provider.

```py
tiles = folium.TileLayer("CartoDB Dark Matter", api_key="YOUR_KEY")
folium.Map(location=[lat, lon], tiles=tiles, zoom_start=zoom_start)
```


### Custom tiles

You can also provide a url template to load tiles from, for example if you use a paid API.
You also have to provide an attribution in that case. For information how that
url template should look like see the Leaflet documentation:
https://leafletjs.com/reference-1.9.4.html#tilelayer.

For a custom CARTO URL, include the key in the URL and leave the
`{s}`, `{z}`, `{x}` and `{y}` placeholders for Leaflet to fill in.

```py
attr = (
    '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> '
    'contributors, &copy; <a href="https://cartodb.com/attributions">CartoDB</a>'
)
tiles = "https://{s}.basemaps.cartocdn.com/light_nolabels/{z}/{x}/{y}.png?key=YOUR_KEY"

folium.Map(location=[lat, lon], tiles=tiles, attr=attr, zoom_start=zoom_start)
```

#### TMS tile rows

XYZ tile rows start at the top of the map. TMS rows start at the bottom.
For a TMS URL, keep `{y}` in the template and pass `tms=True` to `TileLayer`.
Leaflet then requests row `2**z - 1 - y` at zoom `z`.

```py
tiles = folium.TileLayer(
    tiles="https://prod-data.nimbo.earth/mapcache-free/tms/1.0.0/latest@kermap/{z}/{x}/{y}.png",
    tms=True,
    max_zoom=18,
    attr="NIMBO by KERMAP. Contains modified Copernicus Sentinel data 2023.",
)
folium.Map(location=[lat, lon], tiles=tiles, zoom_start=zoom_start)
```

This example uses the fixed June 2023 Sentinel-2 mosaic from
[QuickMapServices](https://qms.nextgis.com/geoservices/9185) without a key.
NIMBO's monthly 10 m mosaics and 2.5 m RGB basemaps derived by super-resolution
require authentication. A tile URL is visible in the exported HTML, so keep
private credentials out of it.

### Request headers

Use `headers` if a tile server needs a header in the requests, for example for authentication.

OpenStreetMap [blocks requests](https://wiki.openstreetmap.org/wiki/Referer) that don't tell where they come from.
Browsers don't send a `Referer` header if you open a map as a local file, like one that you saved with `m.save("map.html")`.
In that case, put the name of your application in the `X-Requested-With` header:

```python
import folium

folium.Map(
    location=[-12.875, -38.625],
    tiles=folium.TileLayer(
        "OpenStreetMap", headers={"X-Requested-With": "<name of your application>"}
    ),
    zoom_start=8,
)
```

### Other tilesets

For a list of many more tile providers go to https://leaflet-extras.github.io/leaflet-providers/preview/.

You can also use the xyzservices package: https://github.com/geopandas/xyzservices.
