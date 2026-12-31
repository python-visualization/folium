# TimestampedWmsTileLayers

Add a time dimension to a WMS tile layer.

### Exploring the WMS with OWSLib

```python
from owslib.wms import WebMapService

url = "https://pae-paha.pacioos.hawaii.edu/thredds/wms/dhw_5km?service=WMS"

web_map_services = WebMapService(url, timeout=100)

print("\n".join(web_map_services.contents.keys()))
```

### Layer metadata

```python
layer = "CRW_SST"
wms = web_map_services.contents[layer]

name = wms.title

lon = (wms.boundingBox[0] + wms.boundingBox[2]) / 2.0
lat = (wms.boundingBox[1] + wms.boundingBox[3]) / 2.0
center = lat, lon

time_interval = "{0}/{1}".format(
    wms.timepositions[0].strip(), wms.timepositions[-1].strip()
)
style = "boxfill/sst_36"

if style not in wms.styles:
    style = None
```

### Map with WmsTileLayer and TimestampedWmsTileLayers

```python
import folium
import folium.plugins

m = folium.Map(location=[-40, -50], zoom_start=5)

wms_tile_layer = folium.WmsTileLayer(
    url=url,
    name=name,
    styles=style,
    fmt="image/png",
    transparent=True,
    layers=layer,
    overlay=True,
    COLORSCALERANGE="1.2,28",
).add_to(m)

folium.plugins.TimestampedWmsTileLayers(
    wms_tile_layer,
    period="PT1H",
    time_interval=time_interval,
).add_to(m)

folium.LayerControl().add_to(m)

m
```

## Use one time slider for WMS tiles and clustered observations

Suppose a raster shows sea surface temperature and a set of stations reports
measurements at different hours. We want the stations to follow the WMS
slider. We also want a reader to hide the buoys, move forward a few hours,
and see the correct buoys when they switch that layer back on.

The example below uses three synthetic snapshots. It starts with the
raster switched off so you can try the marker controls without relying on
a particular date being available on a WMS server. For a real service,
check the layer name, time extent and resolution in its capabilities
document as shown above.

### Match the timestamps

Leaflet.TimeDimension reports time in milliseconds since the Unix epoch.
Convert observations to that same unit in Python. A timestamp with an
explicit offset represents the same instant as its UTC equivalent.

```python
from datetime import datetime, timezone
from math import isfinite

import folium
from branca.element import MacroElement
from folium.plugins import MarkerCluster, TimestampedWmsTileLayers
from jinja2 import Template


def milliseconds(timestamp):
    instant = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
    if instant.utcoffset() is None:
        raise ValueError("Specify a UTC offset for each observation")
    return int(instant.astimezone(timezone.utc).timestamp() * 1000)


hours = [
    "2020-01-01T00:00:00Z",
    "2020-01-01T01:00:00Z",
    "2020-01-01T02:00:00Z",
]
assert milliseconds(hours[1]) == milliseconds("2019-12-31T15:00:00-10:00")
```

At the second hour there are no ship reports. At the third hour one
buoy has moved and another has stopped reporting. These gaps make it
easy to see whether stale markers are being removed.

```python
# Timestamp, group, latitude, longitude, popup text
observations = [
    (hours[0], "Buoys", 21.32, -157.86, "Buoy A: 24.1 C"),
    (hours[0], "Buoys", 21.33, -157.85, "Buoy B: 23.9 C"),
    (hours[0], "Ships", 21.15, -158.10, "Ship C: 24.3 C"),
    (hours[1], "Buoys", 21.32, -157.86, "Buoy A: 24.2 C"),
    (hours[1], "Buoys", 21.33, -157.85, "Buoy B: 24.0 C"),
    (hours[2], "Buoys", 21.40, -157.91, "Buoy A: 24.5 C"),
    (hours[2], "Ships", 21.22, -158.03, "Ship C: 24.6 C"),
]
```

### Index the observations once

Group the rows by time and category before rendering the map. On each
slider change the browser can look up one snapshot directly. String keys
make the JSON representation explicit.

```python
def make_snapshots(rows):
    snapshots = {}
    for timestamp, group, lat, lon, label in rows:
        if not isfinite(lat) or not -90 <= lat <= 90:
            raise ValueError(f"Invalid latitude for {label}")
        if not isfinite(lon) or not -180 <= lon <= 180:
            raise ValueError(f"Invalid longitude for {label}")

        key = str(milliseconds(timestamp))
        frame = snapshots.setdefault(key, {})
        points = frame.setdefault(group, [])
        points.append([lat, lon, str(label)])

    return snapshots


snapshots = make_snapshots(observations)
middle = snapshots[str(milliseconds(hours[1]))]
assert len(middle["Buoys"]) == 2
assert "Ships" not in middle
```

If your data comes from a table, pass an iterator of rows in the same
column order. For example, select the five relevant columns and call
`itertuples(index=False, name=None)` on a pandas DataFrame.

### Keep a single clock

Create the WMS layer and its time control before adding the marker update
code. The time control creates `map.timeDimension`. A second control would
have a separate playback state.

```python
m = folium.Map(location=[21.3, -157.95], zoom_start=9)

raster = folium.WmsTileLayer(
    url="https://pae-paha.pacioos.hawaii.edu/thredds/wms/dhw_5km",
    layers="CRW_SST",
    name="Sea surface temperature",
    fmt="image/png",
    transparent=True,
    overlay=True,
    show=False,
).add_to(m)

TimestampedWmsTileLayers(
    raster,
    time_interval=f"{hours[0]}/{hours[-1]}",
    period="PT1H",
    auto_play=False,
    loop=False,
).add_to(m)
```

Keep one cluster per category for the lifetime of the map. These are the
objects that the layer control will show and hide.

```python
clusters = {
    name: MarkerCluster(name=name, overlay=True).add_to(m)
    for name in ("Buoys", "Ships")
}
```

### Replace the contents of each cluster

A small `MacroElement` connects the time event to the existing clusters.
Its template uses Folium's generated variable names for the map and
clusters. The data passes through Jinja's `tojson` filter. Each popup
uses a text node so a station label containing markup stays plain text.

```python
class ClusterSnapshots(MacroElement):
    _template = Template(
        """
        {% macro script(this, kwargs) %}
        (function () {
            const clock = {{ this._parent.get_name() }}.timeDimension;
            const snapshots = {{ this.snapshots | tojson }};
            const groups = [
                {% for name, cluster in this.clusters.items() %}
                [{{ name | tojson }}, {{ cluster.get_name() }}],
                {% endfor %}
            ];

            function display(time) {
                const frame = snapshots[String(time)] || {};

                for (const [name, cluster] of groups) {
                    cluster.clearLayers();
                    const points = frame[name] || [];
                    const markers = points.map(([lat, lon, label]) => {
                        const text = document.createElement("span");
                        text.textContent = label;
                        return L.marker([lat, lon]).bindPopup(text);
                    });
                    cluster.addLayers(markers);
                }
            }

            clock.on("timeload", function (event) {
                display(event.time);
            });
            display(clock.getCurrentTime());
        })();
        {% endmacro %}
        """
    )

    def __init__(self, snapshots, clusters):
        super().__init__()
        self._name = "ClusterSnapshots"
        self.snapshots = snapshots
        self.clusters = clusters


ClusterSnapshots(snapshots, clusters).add_to(m)
folium.LayerControl(collapsed=False).add_to(m)

m.save("stations.html")
m
```

The initial call to `display` handles maps that already have a current
time when the listener is installed. The listener handles later events,
including the first completed load if the clock was still initializing.

### Check the result

1. Open the saved map and move the slider to the first hour. Zoom in or
   click the buoy cluster to inspect both reports.
2. Hide **Buoys** in the layer control. Move to the second hour.
   **Ships** should now be empty and **Buoys** should remain hidden.
3. Show **Buoys** again. The two reports should belong to the second hour.
4. Move to the third hour. There should be one buoy and one ship.
5. Move back to the first hour twice. Counts should stay the same even
   when a timestamp is revisited.

Only the cluster contents change. Calling `addTo(m)` in the event
handler would force hidden groups back onto the map on every update.

### Adapting the time resolution

The lookup uses exact instants. If a sensor reports at 01:17 and the
slider advances hourly, that report has no matching frame. If your data
represents observations collected during each UTC hour, group by the
start of that hour before calling `make_snapshots`.

```python
def hour_start(timestamp):
    instant = datetime.fromtimestamp(milliseconds(timestamp) / 1000, timezone.utc)
    return instant.replace(minute=0, second=0, microsecond=0).isoformat()


assert milliseconds(hour_start("2020-01-01T01:17:00Z")) == milliseconds(hours[1])
```

This groups all reports in the hour. If you need the latest report per
station instead, select it by station ID and hour before building the
snapshots. The browser receives every row you include in the saved HTML,
even for layers that start hidden. For a long series, filter the time
range and remove unused columns before export.
