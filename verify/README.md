# verify

This directory contains independent consistency checks for the reduced 5G-AKA
case study. The goal is to verify that:

- the standalone reduced prototype produces internally consistent privacy
  metrics;
- the reported boundary appears at the intended target-session step;
- the ablation and budget tables agree with the trace-level witness;
- the paired Murphi model agrees with the standalone verdicts; and
- the response-noise and `alpha` sensitivity sweeps behave monotonically under
  the current reduced calibration.

## Entry Point

From the repository root:

```bash
.venv/bin/python verify/check_reduced_5gaka.py
```

This reruns the reduced 5G-AKA prototype, the sensitivity sweep, and the paired
Murphi pipeline before checking the generated CSV artefacts.

To verify the existing artefacts without rebuilding them:

```bash
.venv/bin/python verify/check_reduced_5gaka.py --skip-run
```

To run the full `101,255 × 2,4` matrix, isolating membership-grid size from
sigma precision:

```bash
.venv/bin/python verify/check_reduced_5gaka_matrix.py
```

To run the full unit/sanitizer/integration/oracle stack in one command:

```bash
.venv/bin/python verify/run_all_checks.py
```

For the standalone three-candidate reduced executable:

```bash
.venv/bin/python verify/check_reduced_5gaka_multicandidate.py
```

For the toy executable and its independent finite-grid oracle:

```bash
.venv/bin/python verify/check_toy_privacy.py
```

## Report Output

Each run writes a machine-readable report to:

```text
verify/results/reduced_5gaka_verification_report_lvl<L>_d<D>.json
```

The matrix summary is
`verify/results/reduced_5gaka_matrix_report.json`. Configuration-specific
snapshots live in `verify/expected/`.

The reports from the runs behind the paper are kept in
[`archived-reports/`](archived-reports/), which reruns do not overwrite.

The reports record:

- the exact files checked;
- each named verification check;
- whether it passed;
- the extracted key values; and
- a final overall status.

`scripts/run_reduced_5gaka_pair_murphi.py` is intentionally fixed at
`lvl101_d2` and serves as a qualitative endpoint cross-check. It is not treated
as a four-configuration numeric sweep.
