# Contributing

## Development setup

Clone [the repository](https://github.com/cleder/pygeoif), create a virtualenv with Python 3.11 or later with `python3 -m venv .venv` and activate it with `source .venv/bin/activate`.

Then install the requirements with `pip install -e ".[dev]"`.

## pre-commit

Install the `pre-commit` hook with:

```bash
pre-commit install
```

and check the code with:

```bash
pre-commit run --all-files
```

## Testing

Run the tests, the examples in the documentation and the static checks with:

```bash
pytest tests
python -m doctest README.md docs/usage.md
ruff check pygeoif
ruff format pygeoif
pyrefly check pygeoif tests
ty check pygeoif tests
zuban check pygeoif
```

Run the Shapely conformance suite with `pytest tests/test_shapely_conformance.py` after installing `.[conformance]`.

## Adding or dropping Python versions

The branch protection rules of `main` and `develop` each list the required status checks by name, and those names contain the Python version, for example `cpython (3.11)`, `pypy (pypy-3.12)` or `static-tests (3.14)`.
When you add or drop a Python or PyPy version in `.github/workflows/run-all-tests.yml`, update the required checks of both branches as well, in the repository settings under *Branches*.

A required check that no job reports stays pending and blocks every pull request into that branch, and a job which is not listed can fail without blocking the merge.
Pre-releases such as `3.16-dev` and GraalPy are deliberately not required.
