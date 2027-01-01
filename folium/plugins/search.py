from collections.abc import Container
from typing import Any, Literal

from branca.element import MacroElement

from folium import FeatureGroup, GeoJson, TopoJson
from folium.elements import JSCSSMixin

# from folium.map import FeatureGroup
# from folium.features import GeoJson, TopoJson
from folium.folium import Map
from folium.plugins import MarkerCluster
from folium.template import Template
from folium.utilities import TypeJsonValue, TypePosition, remove_empty


class Search(JSCSSMixin, MacroElement):
    """
    Adds a search tool to your map.

    Parameters
    ----------
    layer: GeoJson, TopoJson, FeatureGroup, MarkerCluster class object.
        The map layer to index in the Search view.
    search_label: str, optional
        'properties' key in layer to index Search, if layer is GeoJson/TopoJson.
    search_zoom: int, optional
        Zoom level to set the map to on match.
        By default zooms to Polygon/Line bounds and points
        on their natural extent.
        If the match is in a MarkerCluster, the map zooms in further when
        that is needed to show the marker.
    geom_type: str, default 'Point'
        Feature geometry type. "Point", "Line" or "Polygon"
    position: str, default 'topleft'
        Change the position of the search bar, can be:
        'topleft', 'topright', 'bottomright' or 'bottomleft',
    placeholder: str, default 'Search'
        Placeholder text inside the Search box if nothing is entered.
    collapsed: boolean, default False
        Whether the Search box should be collapsed or not.
    **kwargs.
        Assorted style options to change feature styling on match.
        Use the same way as vector layer arguments.

    See https://github.com/stefanocudini/leaflet-search for more information.

    """

    _template = Template("""
        {% macro reset_style(this) %}
            {% if this.is_geojson %}
            {{this.layer.get_name()}}.resetStyle();
            {# TopoJson and GeoJson without a style_function apply styles after loading. #}
            {% if not this.layer.style %}
            {{this.layer.get_name()}}.setStyle(function(feature) {
                return feature.properties && feature.properties.style;
            });
            {% endif %}
            {% endif %}
        {% endmacro %}

        {% macro script(this, kwargs) %}
            var {{this.layer.get_name()}}searchControl = new L.Control.Search({
                layer: {{this.layer.get_name()}},
                {% if this.search_label %}
                propertyName: {{ this.search_label|tojson }},
                {% endif %}
                collapsed: {{this.collapsed|tojson|safe}},
                textPlaceholder: {{ this.placeholder|tojson }},
                position: {{ this.position|tojson }},
            {% if this.geom_type == 'Point' %}
                initial: false,
                {% if this.is_cluster %}
                moveToLocation: function(latlng, title, map) {
                    var cluster = {{this.layer.get_name()}};
                    map.once('moveend', function() {
                        // The marker can still be in a cluster at this zoom level.
                        if (map.hasLayer(cluster)) {
                            cluster.zoomToShowLayer(latlng.layer, function() {
                                latlng.layer.openPopup();
                            });
                        }
                    });
                    map.setView(latlng, {% if this.search_zoom is not none %}{{ this.search_zoom }}{% else %}map.getZoom(){% endif %});
                },
                {% elif this.search_zoom == 0 %}
                {# Leaflet.Search checks zoom for truthiness and would only pan. #}
                moveToLocation: function(latlng, title, map) {
                    map.setView(latlng, 0);
                },
                {% elif this.search_zoom is not none %}
                zoom: {{this.search_zoom}},
                {% endif %}
                hideMarkerOnCollapse: true
            {% else %}
                marker: false,
                moveToLocation: function(latlng, title, map) {
                    var zoom = {% if this.search_zoom is not none %}{{ this.search_zoom }}{% else %}map.getBoundsZoom(latlng.layer.getBounds()){% endif %};
                    map.flyTo(latlng, zoom); // access the zoom
                }
            {% endif %}
                });
                {{this.layer.get_name()}}searchControl.on('search:locationfound', function(e) {
                    {{ reset_style(this) }}
                    {% if this.options %}
                    if (typeof e.layer.setStyle === "function") {
                        e.layer.setStyle({{ this.options|tojavascript }});
                    }
                    {% endif %}
                    if(e.layer._popup) {
                        e.layer.openPopup();
                    } else if ({{this.layer.get_name()}}.getPopup()) {
                        // GeoJsonPopup is bound to the group. Temporarily bind it
                        // to the found feature so its content uses that feature.
                        e.layer.bindPopup({{this.layer.get_name()}}.getPopup())
                            .openPopup().unbindPopup();
                    }
                })
                {% if this.is_geojson %}
                {{this.layer.get_name()}}searchControl.on('search:collapsed', function(e) {
                    {{ reset_style(this) }}
                });
                {% endif %}
            // L.Control.Search adds its layer to the map when the control is
            // added. Remove it again if it was not on the map before, e.g.
            // show=False or a child of a hidden FeatureGroup.
            var {{this.layer.get_name()}}WasOnMap = {{this._parent.get_name()}}.hasLayer( {{this.layer.get_name()}} );
            {{this._parent.get_name()}}.addControl( {{this.layer.get_name()}}searchControl );
            if (!{{this.layer.get_name()}}WasOnMap) {
                {{this.layer.get_name()}}.remove();
            }

        {% endmacro %}
        """)  # noqa

    default_js = [
        (
            "Leaflet.Search.js",
            "https://cdn.jsdelivr.net/npm/leaflet-search@2.9.7/dist/leaflet-search.min.js",
        )
    ]
    default_css = [
        (
            "Leaflet.Search.css",
            "https://cdn.jsdelivr.net/npm/leaflet-search@2.9.7/dist/leaflet-search.min.css",
        )
    ]

    layer: GeoJson | TopoJson | FeatureGroup | MarkerCluster
    search_label: str | None
    search_zoom: int | None
    geom_type: Literal["Point", "Line", "Polygon"]
    position: TypePosition
    placeholder: str
    collapsed: bool
    options: dict[str, Any]

    def __init__(
        self,
        layer: GeoJson | TopoJson | FeatureGroup | MarkerCluster,
        search_label: str | None = None,
        search_zoom: int | None = None,
        geom_type: Literal["Point", "Line", "Polygon"] = "Point",
        position: TypePosition = "topleft",
        placeholder: str = "Search",
        collapsed: bool = False,
        **kwargs: TypeJsonValue,
    ):
        super().__init__()
        assert isinstance(layer, (GeoJson, MarkerCluster, FeatureGroup, TopoJson)), (
            "Search can only index FeatureGroup, "
            "MarkerCluster, GeoJson, and TopoJson layers at "
            "this time."
        )
        self.layer = layer
        self.is_geojson = isinstance(layer, (GeoJson, TopoJson))
        self.is_cluster = isinstance(layer, MarkerCluster)
        self.search_label = search_label
        self.search_zoom = search_zoom
        self.geom_type = geom_type
        self.position = position
        self.placeholder = placeholder
        self.collapsed = collapsed
        self.options = remove_empty(**kwargs)

    def test_params(self, keys: Container[str] | None) -> None:
        if keys is not None and self.search_label is not None:
            assert self.search_label in keys, (
                f"The label '{self.search_label}' was not " f"available in {keys}" ""
            )
        assert isinstance(
            self._parent, Map
        ), "Search can only be added to folium Map objects."

    def render(self, **kwargs: Any) -> None:  # type: ignore[override]
        if isinstance(self.layer, GeoJson):
            features = self.layer.data.get("features", [self.layer.data])
        elif isinstance(self.layer, TopoJson):
            features = self.layer._get_geometries()
        else:
            features = []
        # Each feature can have different properties, or null instead of them.
        keys = tuple(
            dict.fromkeys(
                key for feature in features for key in (feature.get("properties") or {})
            )
        )
        # Without features, e.g. in an empty API response, no label is wrong.
        self.test_params(keys=keys if features else None)

        super().render(**kwargs)
