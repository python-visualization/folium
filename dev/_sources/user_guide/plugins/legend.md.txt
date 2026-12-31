# Legend

Add a `Legend` to explain what the colors on the map mean.

```{code-cell} ipython3
import folium
from folium.plugins import Legend


m = folium.Map([45.52, -122.67], zoom_start=13)

folium.Circle([45.519, -122.705], radius=600, color="green", fill=True).add_to(m)
folium.Circle([45.52, -122.668], radius=300, color="#3388ff", fill=True).add_to(m)

Legend(
    {"Park": "green", "Water": "#3388ff"},
    title="Land use",
    shape="circle",
).add_to(m)

m
```

## Show a legend with a layer

If you add a legend to a layer, it is only shown while that layer is on the map.

```{code-cell} ipython3
m = folium.Map([45.52, -122.67], zoom_start=13)

parks = folium.FeatureGroup("Parks").add_to(m)
folium.Circle([45.519, -122.705], radius=600, color="green", fill=True).add_to(parks)
Legend({"Park": "green"}).add_to(parks)

routes = folium.FeatureGroup("Routes").add_to(m)
folium.PolyLine([[45.51, -122.68], [45.53, -122.65]], color="red").add_to(routes)
Legend({"Bus": "red"}, shape="line", position="bottomleft").add_to(routes)

folium.LayerControl(collapsed=False).add_to(m)

m
```
