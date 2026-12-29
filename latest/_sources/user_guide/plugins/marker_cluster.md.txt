# MarkerCluster

```{code-cell} ipython3
import folium
from folium.plugins import MarkerCluster

m = folium.Map(location=[44, -73], zoom_start=5)

marker_cluster = MarkerCluster().add_to(m)

folium.Marker(
    location=[40.67, -73.94],
    popup="Add popup text here.",
    icon=folium.Icon(color="green", icon="ok-sign"),
).add_to(marker_cluster)

folium.Marker(
    location=[44.67, -73.94],
    popup="Add popup text here.",
    icon=folium.Icon(color="red", icon="remove-sign"),
).add_to(marker_cluster)

folium.Marker(
    location=[44.67, -71.94],
    popup="Add popup text here.",
    icon=None,
).add_to(marker_cluster)

m
```

```{code-cell} ipython3
import numpy as np

size = 100
lons = np.random.randint(-180, 180, size=size)
lats = np.random.randint(-90, 90, size=size)

locations = list(zip(lats, lons))
popups = ["lon:{}<br>lat:{}".format(lon, lat) for (lat, lon) in locations]
```

## Adding all icons in a single call

```{code-cell} ipython3
icon_create_function = """\
function(cluster) {
    return L.divIcon({
    html: '<b>' + cluster.getChildCount() + '</b>',
    className: 'marker-cluster marker-cluster-large',
    iconSize: new L.Point(20, 20)
    });
}"""
```

```{code-cell} ipython3
from folium.plugins import MarkerCluster

m = folium.Map(
    location=[np.mean(lats), np.mean(lons)], tiles="Cartodb Positron", zoom_start=1
)

marker_cluster = MarkerCluster(
    locations=locations,
    popups=popups,
    name="1000 clustered icons",
    overlay=True,
    control=True,
    icon_create_function=icon_create_function,
)

marker_cluster.add_to(m)

folium.LayerControl().add_to(m)

m
```

## Explicit loop allows for customization in the loop.

```{code-cell} ipython3
m = folium.Map(
    location=[np.mean(lats), np.mean(lons)],
    tiles='Cartodb Positron',
    zoom_start=1
)

marker_cluster = MarkerCluster(
    name='1000 clustered icons',
    overlay=True,
    control=False,
    icon_create_function=None
)

for k in range(size):
    location = lats[k], lons[k]
    marker = folium.Marker(location=location)
    popup = 'lon:{}<br>lat:{}'.format(location[1], location[0])
    folium.Popup(popup).add_to(marker)
    marker_cluster.add_child(marker)

marker_cluster.add_to(m)

folium.LayerControl().add_to(m);

m
```

## FastMarkerCluster

`FastMarkerCluster` is not as flexible as MarkerCluster but, like the name suggests, it is faster.

```{code-cell} ipython3
from folium.plugins import FastMarkerCluster

m = folium.Map(
    location=[np.mean(lats), np.mean(lons)],
    tiles='Cartodb Positron',
    zoom_start=1
)

FastMarkerCluster(data=list(zip(lats, lons))).add_to(m)

folium.LayerControl().add_to(m);

m
```

```{code-cell} ipython3
callback = """\
function (row) {
    var icon, marker;
    icon = L.AwesomeMarkers.icon({
        icon: "map-marker", markerColor: "red"});
    marker = L.marker(new L.LatLng(row[0], row[1]));
    marker.setIcon(icon);
    return marker;
};
"""

m = folium.Map(
    location=[np.mean(lats), np.mean(lons)], tiles="Cartodb Positron", zoom_start=1
)

FastMarkerCluster(data=list(zip(lats, lons)), callback=callback).add_to(m)

m
```

### Toggle categories in a shared cluster

Use a `FeatureGroupSubGroup` for each category and add its coordinates with
`FastMarkerCluster`. The layer control toggles categories independently.
Nearby points from all visible categories contribute to the same cluster count.

```{code-cell} ipython3
from folium.plugins import FastMarkerCluster, FeatureGroupSubGroup, MarkerCluster

m = folium.Map(location=[33.69, 73.05], zoom_start=12)
cluster = MarkerCluster(control=False).add_to(m)

sites = {
    "2G": [[33.686, 73.049], [33.690, 73.051]],
    "3G": [[33.689, 73.051]],
    "4G": [[33.691, 73.052], [33.692, 73.053]],
    "5G": [[33.693, 73.054]],
}

for technology, locations in sites.items():
    group = FeatureGroupSubGroup(cluster, name=technology).add_to(m)
    FastMarkerCluster(locations).add_to(group)

folium.LayerControl(collapsed=False).add_to(m)
m
```
