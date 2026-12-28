# `from_wkt` rejects `EMPTY`

pygeoif writes `<TYPE> EMPTY` as the WKT of an empty geometry, but `from_wkt` deliberately raises an error for it, because empty geometries should not be accepted as input, although some constructors such as `LineString([])` still build them.
Shapely does read it, so this is a known difference, and `wkt` output of an empty geometry does not round-trip.
