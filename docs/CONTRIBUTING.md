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
