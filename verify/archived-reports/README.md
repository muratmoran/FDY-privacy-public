# Archived reports

These 18 JSON files are the validation and scalability reports from the July
2026 runs behind the paper "Symbolic Privacy Verification under Cumulative
Leakage". The paper refers to them by their original location,
`verify/results/`. They are kept here because rerunning the checks writes new
reports to that folder.

Local directory prefixes have been removed from file paths. Project paths start
at `FDY-privacy/` or `FDY/`, and temporary build paths at
`fdy_privacy_scalability_`. No other content was changed.

| Files | Contents |
|---|---|
| `reduced_5gaka_verification_report_*` | 352 case-study checks per setting |
| `reduced_5gaka_oracle_report_*` | Comparison with the independent Python oracle |
| `reduced_5gaka_multicandidate_report_*` | 75 three-candidate checks per setting |
| `toy_privacy_report_*` | 38 toy-model checks per setting |
| `reduced_5gaka_matrix_report.json` | Comparison across the four settings |
| `scalability_benchmark.json` | Kernel timings, state counts, commands, source hashes, and platform |

The suffix `lvl<L>_d<D>` gives the number of membership levels and the sigma
precision in decimals. Scalability timings depend on the machine, so a rerun
will not reproduce them exactly.
