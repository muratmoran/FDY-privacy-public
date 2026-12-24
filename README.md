# FDY-privacy

Public implementation artefact for the `FDY-privacy` case studies on symbolic
privacy verification under cumulative leakage.

## Public Repository Boundary

This repository intentionally contains only the implementation, technical
documentation, tests, and reproducible result tables and figures. Manuscript
sources, submission and review correspondence, working notes, locally archived
papers, newly generated machine-specific reports, logs, binaries, and generated compiler output
are kept outside the public file set.

The exclusions are enforced by `.gitignore` and checked in CI by
`scripts/check_public_repo.py`.

## Layout

- `models/`: reduced toy and 5G-AKA models
- `scripts/`: experiment runners and Murphi helper pipeline
- `tests/`: unit tests for reusable reduced-model components
- `verify/`: independent consistency checks for the reduced 5G-AKA model/implementation, with the reports behind the paper in `verify/archived-reports/`
- `.github/workflows/`: CI wiring for property checks and, when `FDY_REPO` is configured, the full stack
- `results/`: reproducible CSV tables and figures; local runs also create ignored logs and binaries
- `core/`: shared FDY-privacy metric code

## Toolchain

Tested environment:

- Python `3.12.7`
- `matplotlib 3.9.2`
- Apple clang `21.0.0`
- macOS on Apple Silicon

Install the pinned Python dependency in a workspace-local environment with:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

## External Prerequisites

The experiments use the base `FDY` verifier, published separately as
[`FDY-public`](https://github.com/muratmoran/FDY-public). The scripts look for
it in a sibling directory named `FDY` and for its translator under the name
`mu`, whereas `FDY-public` builds it as `fdy-verify`. From the directory that
contains this repository, run:

```bash
git clone https://github.com/muratmoran/FDY-public.git FDY
make -C FDY/Murphi3.1/src
ln -s fdy-verify FDY/Murphi3.1/src/mu
```

The scripts then compile against the fuzzy core in `../FDY/Murphi3.1/fuzzy` and
call `../FDY/Murphi3.1/src/mu` directly; neither needs to be on `PATH`.

Use a version of `FDY-public` that includes the `mu_io.C` memory-option fix.
Without it, the paired Murphi runs may abort with `std::bad_alloc`.

Required external tools:

- `g++` or compatible C++ compiler with C++17 support for the executable prototypes
- the Murphi translator binary `../FDY/Murphi3.1/src/mu`

## Reproducing the Main Results

Run the dependency-free property smoke test first:

```bash
python3 tests/run_reduced_5gaka_property.py
```

From the repository root:

```bash
.venv/bin/python verify/run_all_checks.py
```

The main matrix is the Cartesian product
`levels={101,255} × sigma_decimals={2,4}`. This separates membership-lift grid
effects from fixed-point sigma precision effects.

## Hardware Note

Tested hardware for the current reduced artefact:

- CPU: Apple M4 Pro
- CPU cores: 14 logical / 14 physical as reported by `sysctl`
- RAM: `51539607552` bytes (`48 GiB`)

For the current reduced Murphi models, the verifier runs are small. The generated summary in `results/tables/reduced_5gaka_pair_murphi_summary.csv` shows `8-9` explored states and about `0.1s` runtime per paired model on the tested machine. In practice, these reduced explorations do not require high-end hardware; the specification above is the tested reference platform used for the present artefact.

## Output Locations

The main generated outputs are written under:

- `results/tables/`
- `results/figures/`
- `results/logs/`
- `results/bin/`

The paired Murphi summary table is:

```text
results/tables/reduced_5gaka_pair_murphi_summary.csv
```

The default reduced 5G-AKA summary table is:

```text
results/tables/reduced_5gaka_summary_lvl101_d2.csv
```

## License

Released under the MIT License — see [LICENSE](LICENSE).

This covers everything in this repository: the models, metric core, experiment
runners, verification checks, tests, and the generated result tables and figures.
No third-party code is vendored here; `matplotlib`, the sole runtime dependency
(`requirements.txt`), is installed from PyPI under its own permissive licence.
