# scripts

This directory is reserved for:

- build scripts
- verifier run scripts
- leakage-threshold sweeps
- trace extraction helpers

Current entry point:

- `run_toy_privacy_experiments.py`: builds the toy privacy experiment against the sibling `FDY` fuzzy core and emits CSV tables for a gradual anonymity trace and a `tau_priv` budget sweep
- `run_reduced_5gaka_experiments.py`: builds the reduced two-user `5G-AKA` privacy experiment against the sibling `FDY` fuzzy core and emits paired trace, separation-summary, `tau_priv`, and site-ablation tables
- `run_reduced_5gaka_sensitivity.py`: compiles the reduced two-user `5G-AKA` prototype and emits dense response-noise and `alpha` sensitivity sweeps together with PNG figures
- `run_reduced_5gaka_pair_murphi.py`: materializes safe, concealed-only, response-only, and leaky paired Murphi models, compiles the verifiers against the sibling `FDY` fuzzy core, runs the invariants, extracts failing traces, and emits `results/tables/reduced_5gaka_pair_murphi_summary.csv`
- `run_scalability_benchmark.py`: measures the cumulative-leakage/privacy-map kernel across membership grids, candidate counts, and bounded session horizons, then measures exact Murphi state growth on generated no-merge branching models whose encoded state size approximates the paired 5G-AKA model. The full run writes `verify/results/scalability_benchmark.json`; use `--quick` for a smoke run.

Run the reproducible scalability matrix from the repository root:

```bash
python3 scripts/run_scalability_benchmark.py \
  --output verify/results/scalability_benchmark.json
```
