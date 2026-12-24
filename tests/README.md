# tests

This directory contains unit tests for reusable reduced-model components.

These tests are deliberately different from the broader `verify/` checks:

- `tests/` exercises isolated implementation units;
- `verify/` checks end-to-end pipeline and cross-model consistency.

## Entry Point

From the repository root:

```bash
.venv/bin/python tests/run_reduced_5gaka_unit.py \
  --levels 101 --sigma-decimals 2
.venv/bin/python tests/run_reduced_5gaka_unit.py \
  --levels 255 --sigma-decimals 2
```

The script compiles and runs a small C++ unit-test binary against the shared
reduced privacy-metric component in `core/`.

For randomized property-style checks over the reduced privacy metrics:

```bash
.venv/bin/python tests/run_reduced_5gaka_property.py
```

For a stricter memory/UB pass on the same components:

```bash
.venv/bin/python tests/run_reduced_5gaka_sanitized.py
```

The unit and property suites include non-vacuous witnesses proving that the
configured membership grid affects candidate scores. They also lock the
inclusive `mu >= alpha` threshold convention.

The scalability runner's matrix arithmetic, generated Murphi model, and output
parsers have focused standard-library unit tests:

```bash
python3 -m unittest tests/test_run_scalability_benchmark.py
```
