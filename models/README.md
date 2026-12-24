# models

This directory is reserved for protocol models:

- toy identity-hiding models
- reduced `5G-AKA` privacy models
- later regressions or ablations

Current prototype:

- `toy_privacy_experiment.cpp`: executable toy privacy model that derives a candidate identity possibility map from the FDY fuzzy core and reports `A_eff`, `A_norm`, `H_priv`, and unlinkability-threshold collapse
- `reduced_5gaka_privacy_experiment.cpp`: reduced two-user `5G-AKA` challenge model with session-1 anchor / session-2 hidden target worlds, explicit concealed-identity and response leakage sites, and outputs for paired traces, separation summaries, site ablation tables, and `tau_priv`
- `reduced_5gaka_pair_template.m`: paired Murphi template for the reduced two-world `5G-AKA` challenge with independent concealed-site and response-site leakage toggles
- `reduced_5gaka_pair_*_driver.cpp`: verifier entry points emitted by the Murphi runner for the safe, concealed-only, response-only, and leaky paired models
