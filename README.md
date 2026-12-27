# PyGeoIf

<!-- inclusion-marker-do-not-remove -->

PyGeoIf provides a [GeoJSON-like protocol](https://gist.github.com/2217756) for geo-spatial (GIS) vector data.

Other Python programs and packages that you may have heard of that implement this protocol:

- [ArcPy](https://www.esri.com/about/newsroom/arcuser/geojson/)
- [descartes](https://docs.descarteslabs.com/)
- [PySAL](http://pysal.geodacenter.org/)
- [Shapely](https://github.com/Toblerity/Shapely)
- [pyshp](https://pypi.python.org/pypi/pyshp)
- [GeoPandas](https://geopandas.org/)
- [Karta](https://github.com/fortyninemaps/karta)
- [mapnik](https://github.com/mapnik/mapnik)

When you want to write your own geospatial library with support for this protocol you may use pygeoif as a starting point and build your functionality on top of it.
It has no requirements outside the Python standard library and is therefore easy to integrate into your project.
It is tested on [CPython](https://python.org), [PyPy](https://www.pypy.org/) and [GraalPy](https://www.graalvm.org/python/), but it should work on alternative Python implementations (that implement the language specification *>=3.11*) as well.

You may think of pygeoif as a 'shapely ultralight' which lets you construct geometries and perform **very** basic operations like reading and writing geometries from/to WKT, constructing line strings out of points, polygons from linear rings, multi polygons from polygons, etc.
It was inspired by shapely and implements the geometries in a way that when you are familiar with pygeoif, you will feel right at home with shapely or the other way round.
It provides Hypothesis strategies for all geometries for property based testing with [Hypothesis](https://hypothesis.works).

It was written to provide clean and python only geometries for [fastkml](http://pypi.python.org/pypi/fastkml/)

[![Documentation](https://readthedocs.org/projects/pygeoif/badge/?version=latest)](https://pygeoif.readthedocs.io/en/latest/?badge=latest) [![Codecov](https://codecov.io/gh/cleder/pygeoif/branch/main/graph/badge.svg?token=2EfiwBXs9X)](https://codecov.io/gh/cleder/pygeoif) [![Tested with Hypothesis](https://img.shields.io/badge/hypothesis-tested-brightgreen.svg)](https://hypothesis.readthedocs.io) [![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff) [![Openhub](https://www.openhub.net/p/pygeoif/widgets/project_thin_badge.gif)](https://www.openhub.net/p/pygeoif/) [![CodeFactor](https://www.codefactor.io/repository/github/cleder/pygeoif/badge/main)](https://www.codefactor.io/repository/github/cleder/pygeoif/overview/main) [![pre-commit](https://img.shields.io/badge/pre--commit-enabled-brightgreen?logo=pre-commit)](https://github.com/pre-commit/pre-commit) [![Supported Python versions](https://img.shields.io/pypi/pyversions/pygeoif.svg)](https://pypi.python.org/pypi/pygeoif/) [![Supported Python implementations](https://img.shields.io/pypi/implementation/pygeoif.svg)](https://pypi.python.org/pypi/pygeoif/) [![Latest Version](https://img.shields.io/pypi/v/pygeoif.svg)](https://pypi.python.org/pypi/pygeoif/) [![Conda Version](https://img.shields.io/conda/vn/conda-forge/pygeoif.svg)](https://anaconda.org/conda-forge/pygeoif) [![License](https://img.shields.io/pypi/l/pygeoif.svg)](https://pypi.python.org/pypi/pygeoif/) [![Downloads](https://img.shields.io/pypi/dm/pygeoif.svg)](https://www.pepy.tech/projects/pygeoif)

## Installation

You can install PyGeoIf from pypi using pip:

```bash
pip install pygeoif
```

## Example

```pycon
>>> from pygeoif import geometry
>>> p = geometry.Point(1, 1)
>>> p.__geo_interface__
{'type': 'Point', 'bbox': (1, 1, 1, 1), 'coordinates': (1, 1)}
>>> print(p)
POINT (1 1)
>>> p
Point(1, 1)
>>> l = geometry.LineString([(0.0, 0.0), (1.0, 1.0)])
>>> l.bounds
(0.0, 0.0, 1.0, 1.0)
>>> print(l)
LINESTRING (0.0 0.0, 1.0 1.0)

```

You find more examples in the [tests](https://github.com/cleder/pygeoif/tree/main/tests) directory which cover every aspect of pygeoif or in [fastkml](http://pypi.python.org/pypi/fastkml/).

## Documentation

The [documentation](https://pygeoif.readthedocs.io/) describes the usage and the full API.
To work on pygeoif, see the [contributing guide](https://github.com/cleder/pygeoif/blob/develop/docs/CONTRIBUTING.md).

## Acknowledgments

The tests were improved with [mutmut](https://github.com/boxed/mutmut) which discovered some nasty edge cases.
