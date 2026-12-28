# Usage

This page covers the basics.
See the [API Reference](modules.rst) for every class and function.

## Common attributes

All geometries and features implement `__geo_interface__`, an interface to [GeoJSON](https://geojson.org/).

All geometries also have:

- `geom_type`: the geometry type of the object
- `bounds`: a `(minx, miny, maxx, maxy)` tuple that bounds the object
- `wkt`: the Well Known Text representation of the object
- `convex_hull`: the smallest convex `Polygon` containing all the points of the object.
  For two points the hull collapses to a `LineString`, for one to a `Point`.
  For three-dimensional objects only their projection in the xy plane is considered.
  Empty objects return `None`.

## Creating geometries from other data

`from_wkt` creates a geometry from its WKT representation:

```pycon
>>> from pygeoif import from_wkt
>>> print(from_wkt("POINT (0 1)"))
POINT (0 1)

```

`shape` creates a geometry from a GeoJSON-like dictionary, or from any object which provides `__geo_interface__`, such as a Shapely geometry:

```pycon
>>> from pygeoif import shape
>>> shape({"type": "Point", "coordinates": (0.0, 1.0)})
Point(0.0, 1.0)

```

GeoJSON has a `GeometryCollection` type, but the Shapefile format does not, and many GIS viewers do not support it.
