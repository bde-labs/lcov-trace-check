Saved LCOV tracefiles can contain inconsistent summaries and malformed records that are easy to miss.

![Checks](https://github.com/bde-labs/lcov-trace-check/actions/workflows/checks.yml/badge.svg) ![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue) ![Zero dependencies](https://img.shields.io/badge/dependencies-zero-brightgreen) ![MIT](https://img.shields.io/badge/license-MIT-blue)

## 30-second quickstart

Run directly with uvx:

```sh
uvx --from git+https://github.com/bde-labs/lcov-trace-check lcov-trace-check coverage.info
```

Or install with pipx:

```sh
pipx install git+https://github.com/bde-labs/lcov-trace-check
lcov-trace-check coverage.info
```

From a checkout, Python needs no installation:

```sh
python3 -B -m lcov_trace_check samples/clean.info
```

Output:

```text
totals sections=1 da=2 hit=1
verdict clean
```

Use `-` to read standard input. Exit status 0 means clean, 1 means findings, and 2 means invalid arguments or unreadable input.

## What it checks

The checker reports section shape, duplicate records, invalid record values, and summary counts. It prints line numbers and paths for findings, followed by totals and a verdict. Some records are reported as unchecked; repeated paths under different test names are informational.

## Scope and non-goals

The checker reads one saved tracefile offline. It does not collect coverage, inspect source files, merge traces, or enforce coverage thresholds.

## Contributing

Run `bash check` from the project directory. The test suite uses the Python standard library and needs no network access.
