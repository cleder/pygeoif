# Changelog

## 2.0.0 (unreleased)

- `geoms` of multi-part geometries and collections and `Polygon.interiors` are tuples instead of generators, so they support `len()` and indexing, as in Shapely (#430).
  The members, their order and the skipping of empty ones stay the same.
  Unlike the generators, a tuple is false when it is empty, and iterating over it again starts from the first item.
  `next()` of it raises `TypeError`; use `x.geoms[0]` or `next(iter(x.geoms))`, and likewise for `interiors`.
- remove `geoms` of `LineString` and `LinearRing`, which Shapely does not have (#430).
  Use `coords`.
- remove `len()` of multi-part geometries and collections, as in Shapely (#430).
  It raises `TypeError`; use `len(x.geoms)`.
- `Polygon.coords` raises `NotImplementedError`, as in Shapely (#430).
  Use `polygon.exterior.coords` and the `coords` of the rings in `polygon.interiors`.

## 1.8.0 (2027/01/01)

- add `ShapelyError`, `GEOSException` and `DimensionError` to `pygeoif.errors` (#428).
  `except GEOSException` now catches `WKTParserError` from `from_wkt`.
  `GEOSException` is an alias of `pygeoif.exceptions.GeometryError`, as pygeoif does not use GEOS.
- document updating the required status checks when Python versions change.
- pygeoif no longer uses `Polygon.coords`, `LineString.geoms` or the `len()` of multi-part geometries and collections internally (#443).
  Subclass overrides of these accessors no longer change what pygeoif derives from them, such as the WKT, the repr, `has_z` and the equality of collections.
- add a conformance test against the latest Shapely (#426).
- fix `copy.copy`, `copy.deepcopy` and unpickling raising `AttributeError` for all geometries.
  Features can be deep-copied and unpickled as well.
  Geometries also support pickle protocols 0 and 1, and subclasses can return `None` for the slot state (#497).
- expose `shape`, `mapping`, and `box` from `pygeoif.geometry`, and `box` from `pygeoif` (#427).
- expose `orient` from `pygeoif.geometry.polygon` with Shapely's `sign` parameter (#427).
  The built-in `True` and `False` keep their meaning, and `ccw=` takes precedence when set to `True` or `False`.
  Positional numbers are now read as a sign.
  This reverses the winding for `0` (now counterclockwise) and `-1` (now clockwise).
  `orient(polygon, ccw=None)` previously gave a clockwise exterior and now gives a counterclockwise exterior, because `ccw=None` uses `sign`, which defaults to `1.0`.
  Passing `None` for both the sign and `ccw` raises `TypeError`.
- rename the first parameter of `force_2d` and `force_3d` from `context` to `geometry`, as in Shapely (#427).
  The `context=` keyword still works in 1.x and emits a `DeprecationWarning`.

## 1.7.0 (2026/12/28)

- `convex_hull` is faster for collinear and gridded points, which the fix for #453 had made slower (#473).
- fix `is_ccw` and `orient` getting the direction of a ring wrong when its area is lost to rounding, such as for very small or nearly degenerate rings.
  They use the new `functions.ring_direction`; `signed_area` is unchanged.
- `MultiPoint`, `MultiLineString` and `MultiPolygon` no longer keep empty members, as `GeometryCollection` does not, so `len()` matches the number of `geoms`.
  `len()` no longer counts empty members, so `unique=True` keeps none of them instead of one, the repr of a `MultiLineString` no longer shows them, and `has_z` of a collection with only empty members is `None` instead of `False`.
  A `MultiPoint` of values which are not numbers, such as `[("a", "b")]`, raises `TypeError` when it is built instead of when its points are read.
- `unique=True` compares the geometries as they are built, so it no longer keeps members which only differ before they are built, such as lines with a repeated or an empty point (#469) or a polygon with an empty hole.
  Every member is built, so an invalid one raises even when it duplicates another.
- fix lines and rings losing coordinates of points given as an `array.array` which is reused for every point, and accept points which can be read only once, such as generators, without `unique=True`.
  Consecutive equal points given as different types, such as an `array.array` and a tuple, are now merged in lines and rings.
- `MultiPolygon` raises `TypeError` for a polygon with more than two items instead of silently dropping its holes.
  Holes are given in one sequence, `(shell, [hole, hole])`, not as `(shell, hole, hole)` as in the `__geo_interface__`.
- fix `force_2d`, `force_3d` and `move_coordinates` raising `TypeError` for coordinates which are not `int` or `float`, such as `Decimal` or `Fraction`.
  The values of the vector must still be of a type which can be added to the coordinates, so moving `Decimal` coordinates by `float` values raises `TypeError`.
- `force_2d` keeps x and y as they are instead of adding zero to them, so that `-0.0` and high-precision values are unchanged.
  A point with only one value, in the `__geo_interface__` of another object, raises `ValueError` instead of getting `0` as y.
- fix `convex_hull` dropping vertices for coordinates of narrow float types such as `numpy.float32` (#464).
- fix comparing features with a `GeometryCollection` raising `KeyError`, and `GeometryCollection` subclasses never being equal (#461).
- fix `__geo_interface__` raising `AttributeError` for features with empty geometries.
  Their `geometry` is now `None` and they have no `bbox` (#462).
- `FeatureCollection.bounds` skips empty geometries instead of raising or returning `NaN` (#463).
- fix `MultiPolygon(..., unique=True)` raising `TypeError` for holes given as `None` (#459).
- fix `MultiPolygon(..., unique=True)` returning an empty geometry for Polygon objects whose coords are iterators (#460).
- fix `unique=True` losing coordinates of points, lines and rings which can be read only once, or which reuse one list or array for every point (#447).
- fix `MultiLineString(..., unique=True)` raising `TypeError` for points given as `array.array`.
- fix `force_3d` adding its z argument to existing z values instead of preserving them.
- fix `force_2d` and `force_3d` raising `AttributeError` for empty geometries.
- fix `compare_coordinates` raising `OverflowError` or `ValueError` instead of returning `False` for values which cannot be converted to `float`, such as those in the `__geo_interface__` of another object compared with `==`.
- fix `compare_geo_interface` reporting geometry collections of different length as equal when the extra member has the type `None` and no coordinates.
- replace `mypy` with `pyrefly`, `ty`, and `zuban` for static type checking.
- fix `centroid` and `signed_area` losing precision for coordinates far from the origin, which made `LinearRing.centroid` silently inaccurate or `None` for valid rings in projected coordinate systems with a large false easting/northing.
- fix `convex_hull` returning incorrect vertices when the orientation calculation overflows, underflows or loses precision (#453).
- fix WKT parsing for coordinates with a plus sign.
- `from_wkt` raises `WKTParserError` for all invalid coordinate values, including the ones which raised `DimensionError`, `ValueError`, `OverflowError` or `IndexError` before.
- `from_wkt` rejects text which it silently ignored before, such as anything between rings or after the closing parenthesis, and unbalanced parentheses.
- fix `from_wkt` failing on, or merging the polygons of, a `MULTIPOLYGON` with spaces between parentheses.
- handle empty feature collections: `FeatureCollection.bounds` returns `()`, its `__geo_interface__` has no `bbox`, and comparing requires the other interface to have `features`.
- rewrite the WKT parser using structural pattern matching.
- `from_wkt` rejects more malformed input, such as mismatched nesting in `MULTIPOINT`.
- fix `from_wkt` taking quadratic time to reject malformed input (#398).
- accept any whitespace, such as tabs, between the parts of a WKT string, except directly after the `SRID` prefix (#421).
- `from_wkt` rejects `M` and `ZM` geometries, whose measures were read as z values before, and requires three coordinates for `Z` geometries (#424).
- the WKT of a geometry has the `Z` tag only if all its points have a z value.
- constructors also accept `Point((x, y))` and `Point(point)`, `Point` objects as coordinates of lines, rings, polygons and multi part geometries, and `Polygon` objects in `MultiPolygon`, as Shapely does (#437).
- fix a list and a tuple with the same values not being recognised as duplicates.
- `MultiPolygon(..., unique=True)` compares rings as they are built, so an unclosed and a closed ring with the same points are duplicates.
- remove `split_wkt_components` from `pygeoif.factories`.
- convert the README and documentation to Markdown, as PyPI does not render reStructuredText descriptions at the moment.
- fix Hypothesis strategies drawing latitude for x and longitude for y.
  Strategies whose `Srs` has different x and y bounds, such as `epsg4326`, now generate different values (#444).
- Hypothesis strategies without an `Srs` no longer discard most of the larger geometries, which failed the `filter_too_much` health check (#474).
  Coordinates are limited to the range of 32 bit floats when they are drawn, so more of them are very large.
  This also applies to an `Srs` with a `None` bound.
  If both bounds of an axis are `None`, coordinates come from either -1e6 to 1e6 or the full range, so ordinary values stay common.

## 1.6.0 (2025/10/01)

- drop Python 3.8 support
- add GraalPy to test matrix

## 1.5.1 (2024/12/05)

- expose `force_2d` and `force_3d` factories in the top-level module.
- fix WKT parsing for nested GeometryCollections.
- fix WKT output for MultiPoints.
- make hypothesis strategy for GeometryCollections recursive, so that it can generate nested collections.
- add Python 3.14 to test matrix.

## 1.5.0 (2024/05/11)

- fix handling of empty geometries.
- more hypothesis tests

## 1.4.0 (2024/03/25)

- add Hypothesis tests [Ben Shaver, Christian Ledermann]
- fix `convex_hull` edge-cases discovered by Hypothesis tests
- fix `from_wkt` to include multi geometries in GeometryCollections
- drop Python 3.7 support

## 1.3.0 (2024/02/05)

- add Python 3.13 to supported versions
- remove `maybe_valid` methods
- GeoType and GeoCollectionType protocols to use a property instead of an attribute

## 1.2.0 (2023/11/27)

- Geometries are now immutable (but not hashable)
- add `force_2d` and `force_3d` factories [Alex Svetkin]

## 1.1.1 (2023/10/27)

- Use `pyproject.toml`, remove `setup.py` and `MANIFEST.in`

## 1.1 (2023/10/13)

- Fix nested MultiGeometries
- Improve type annotations
- Add Python 3.12 to supported versions
- Last version to support Python 3.7

## 1.0 (2022/09/29)

- Add type annotations
- refactor
- changes to keep functionality and interface close to `shapely`
- remove support for python 2
- minimum python version is 3.7
- rename `as_shape` to `shape`
- add `box` factory
- format with black
- reconstruct objects from their representation
- Parse WKT that is not in upper case.
- Centroid for LinearRings
- Convex Hull
- implement equality `__eq__` operator (`==`)
- `is_empty` and `bool`
- drop duplicate points when creating LineStrings

## 0.7 (2017/05/04)

- fix broken multipolygon [mindflayer]
- add "bbox" to `__geo_interface__` output [jzmiller1]

## 0.6 (2015/08/04)

- Add id to feature [jzmiller1]

## 0.5 (2015/07/13)

- Add `__iter__` method to FeatureCollection and GeometryCollection [jzmiller1].
- add pypy and pypy3 and python 3.4 to travis.
- Add tox configuration for performing local testing [Ian Lee].
- Add Travis continuous deployment.

## 0.4 (2013/10/25)

- after a year in production promote it to `Development Status :: 5 - Production/Stable`
- MultiPolygons return tuples as the `__geo_interface__`

## 0.3.1 (2012/11/15)

- specify minor python versions tested with Travis CI
- fix for signed area

## 0.3 (2012/11/14)

- add GeometryCollection
- len(Multi*) and len(GeometryCollection) returns the number of contained Geometries
- add `orient` function to get clockwise or counterclockwise oriented polygons
- add `signed_area` function
- add `_set_orientation` method to lineStrings, Polygons and MultiPolygons

## 0.2.1 (2012/08/02)

- `as_shape` also accepts an object that is neither a dictionary nor has a `__geo_interface__` but can be converted into a `__geo_interface__` compliant dictionary

## 0.2 (2012/08/01)

- change license to LGPL
- add wkt as a property
- `as_shape` also accepts a `__geo_interface__` compliant dictionary
- test with python3

## 0.1 (2012/07/27)

- initial release
