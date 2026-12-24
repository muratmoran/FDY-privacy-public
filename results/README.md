# results

This directory is reserved for generated outputs:

- raw traces
- tables
- figures
- sensitivity sweeps

Configuration-suffixed tables are generated for all four combinations:

- `lvl101_d2`
- `lvl255_d2`
- `lvl101_d4`
- `lvl255_d4`

Each reduced 5G-AKA configuration includes trace, summary, budget, ablation,
response-boundary, and alpha-sensitivity CSV files. The toy and
three-candidate experiments use the same suffixes. The fixed default paired
Murphi summary is `tables/reduced_5gaka_pair_murphi_summary.csv`.

Current generated figures:

- `figures/reduced_5gaka_response_boundary_<suffix>.png`
- `figures/reduced_5gaka_alpha_sensitivity_<suffix>.png`

Current generated logs:

- `logs/run_reduced_5gaka_pair_safe.log`
- `logs/run_reduced_5gaka_pair_concealed_only.log`
- `logs/run_reduced_5gaka_pair_response_only.log`
- `logs/run_reduced_5gaka_pair_leaky.log`
- `logs/trace_reduced_5gaka_pair_response_only.log`
- `logs/trace_reduced_5gaka_pair_leaky.log`
