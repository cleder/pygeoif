#!/bin/sh
# Type check used by mutmut to discard mutants that do not type check.
# A script, because pyprojectsort sorts the items of arrays in pyproject.toml.
# The "pyrefly" item after it tells mutmut how to parse the report.
# "redundant-cast" is ignored: it says nothing about whether a mutant is valid,
# and mutmut stops when it cannot attribute an error to a mutant.
exec pyrefly check --output-format=json --use-ignore-files=false --ignore=redundant-cast
