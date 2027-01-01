---
title: "Factories"
description: "Reference for the public conversion and normalization helpers in pygeoif.factories."
---

`pygeoif.factories` exports the main conversion helpers that turn external representations into geometry values or normalize existing geometry objects.

Import paths:

- `from pygeoif import shape, mapping, box, from_wkt, force_2d, force_3d, orient`
- `from pygeoif.geometry import shape, mapping, box`
- `from pygeoif.factories import box`
- `from pygeoif.geometry.polygon import orient`

## Public Functions

### `orient`

```python
orient(polygon: Polygon, sign: float | None = 1.0, *, ccw: bool | None = None) -> Polygon
```

Returns a new polygon whose exterior and interior rings are oriented consistently.
For numeric signs, the exterior is clockwise if `sign < 0.0` and counterclockwise otherwise.
Boolean values `True` and `False` request a counterclockwise and clockwise exterior, respectively.
Use `ccw=True` or `ccw=False` to override `sign`.
With `ccw=None`, the direction comes from `sign`, which defaults to `1.0` for a counterclockwise exterior.
Passing `None` for both `sign` and `ccw` raises `TypeError`.
Holes wind in the opposite direction.
Rings with zero area keep their point order.

### `box`

```python
box(minx: float, miny: float, maxx: float, maxy: float, ccw: bool = True) -> Polygon
```

Builds a rectangular polygon from a bounding box.

### `shape`

```python
shape(
    context: Union[GeoType, GeoCollectionType, GeoInterface, GeoCollectionInterface]
) -> Union[Geometry, GeometryCollection]
```

Copies coordinates from a GeoJSON-like mapping or any object with `__geo_interface__` and returns a new geometry.

### `from_wkt`

```python
from_wkt(geo_str: str) -> Optional[Union[Geometry, GeometryCollection]]
```

Parses supported WKT into a geometry object.
Raises `WKTParserError` on malformed or unsupported input.

### `mapping`

```python
mapping(ob: Union[GeoType, GeoCollectionType]) -> Union[GeoCollectionInterface, GeoInterface]
```

Returns the object's `__geo_interface__` mapping directly.

### `force_2d`

```python
force_2d(geometry: Union[GeoType, GeoCollectionType]) -> Union[Geometry, GeometryCollection]
```

Drops Z values recursively by rebuilding the geometry from its protocol mapping, keeping only x and y of every point.
Empty geometries stay empty.
The `context=` keyword still works in 1.x and emits a `DeprecationWarning`.

### `force_3d`

```python
force_3d(
    geometry: Union[GeoType, GeoCollectionType],
    z: float = 0,
) -> Union[Geometry, GeometryCollection]
```

Adds Z values recursively.
Existing Z values are preserved; only coordinates without one get `z`, and any dimension beyond the third is dropped.
Empty geometries stay empty.
The `context=` keyword still works in 1.x and emits a `DeprecationWarning`.

## Parameters

| Function | Parameter | Type | Default | Description |
|---|---|---|---|---|
| `orient` | `polygon` | `Polygon` | — | Polygon to reorient. |
| `orient` | `sign` | `float \| None` | `1.0` | Numeric sign for exterior winding. Not used when `ccw` is set. |
| `orient` | `ccw` | `bool \| None` | `None` | Keyword override for exterior winding. |
| `box` | `minx`, `miny`, `maxx`, `maxy` | `float` | — | Bounding box limits. |
| `box` | `ccw` | `bool` | `True` | Output ring winding direction. |
| `shape` | `context` | `Union[GeoType, GeoCollectionType, GeoInterface, GeoCollectionInterface]` | — | Mapping or protocol object to copy. |
| `from_wkt` | `geo_str` | `str` | — | WKT string to parse. |
| `mapping` | `ob` | `Union[GeoType, GeoCollectionType]` | — | Protocol-compatible object to inspect. |
| `force_2d` | `geometry` | `Union[GeoType, GeoCollectionType]` | — | Geometry or collection to normalize. |
| `force_3d` | `geometry` | `Union[GeoType, GeoCollectionType]` | — | Geometry or collection to normalize. |
| `force_3d` | `z` | `float` | `0` | Default Z value for 2D coordinates. |

## Examples

Converting from a mapping:

```python
from pygeoif import mapping, shape

payload = {"type": "Point", "coordinates": (1, 2)}
point = shape(payload)
print(mapping(point))
```

Dimensional normalization:

```python
from pygeoif import LineString, force_2d, force_3d

line = LineString([(0, 0), (1, 1)])
print(force_3d(line, z=10).wkt)
print(force_2d(force_3d(line, z=10)).wkt)
```

## Source Notes

- `shape()` dispatches by the input mapping's `type` field.
- `from_wkt()` uses a regular expression plus type-specific parsers for each supported geometry.
- `force_2d()` and `force_3d()` walk the coordinates with `map_geo_interface()` in `pygeoif/traversal.py`; existing Z values are not moved by `force_3d()`.

## Related API

- [Functions](/docs/api-reference/functions)
- [Exceptions](/docs/api-reference/exceptions)
- [Types And Protocols](/docs/api-reference/types-and-protocols)
