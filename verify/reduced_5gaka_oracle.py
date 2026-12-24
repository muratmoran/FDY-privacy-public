#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
VERIFY_RESULTS = ROOT / "verify" / "results"
TABLES = ROOT / "results" / "tables"

CANDIDATES = {
    "UE_A": {"concealed_fp": 96.0, "response_fp": 112.0},
    "UE_B": {"concealed_fp": 160.0, "response_fp": 144.0},
}


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def gaussian_membership(x: float, mean: float, sigma: float) -> float:
    if sigma <= 0.0:
        raise ValueError("sigma must be positive")
    d = x - mean
    return math.exp(-(d * d) / (2.0 * sigma * sigma))


def quantize_membership(value: float, levels: int) -> float:
    if levels < 2:
        raise ValueError("membership levels must be at least 2")
    scale = levels - 1
    level = math.floor(value * scale + 0.5)
    level = min(scale, max(0, level))
    return level / scale


def oracle_privacy_map(
    row: dict[str, str], levels: int
) -> tuple[dict[str, float], bool, bool]:
    raw: dict[str, float] = {}
    continuous_raw: dict[str, float] = {}
    quantization_observed = False
    concealed_mean = float(row["target_concealed_mean"])
    concealed_sigma = float(row["target_concealed_sigma"])
    response_mean = float(row["target_response_mean"])
    response_sigma = float(row["target_response_sigma"])
    for name, candidate in CANDIDATES.items():
        concealed_continuous = gaussian_membership(
            candidate["concealed_fp"], concealed_mean, concealed_sigma
        )
        response_continuous = gaussian_membership(
            candidate["response_fp"], response_mean, response_sigma
        )
        concealed_mu = quantize_membership(concealed_continuous, levels)
        response_mu = quantize_membership(response_continuous, levels)
        quantization_observed = quantization_observed or (
            abs(concealed_mu - concealed_continuous) > 1e-12
            or abs(response_mu - response_continuous) > 1e-12
        )
        raw[name] = concealed_mu * response_mu
        continuous_raw[name] = concealed_continuous * response_continuous
    max_score = max(raw.values())
    if max_score <= 0.0:
        privacy_map = {name: 0.0 for name in raw}
    else:
        privacy_map = {name: value / max_score for name, value in raw.items()}

    continuous_max = max(continuous_raw.values())
    if continuous_max <= 0.0:
        continuous_map = {name: 0.0 for name in continuous_raw}
    else:
        continuous_map = {
            name: value / continuous_max for name, value in continuous_raw.items()
        }
    map_quantization_observed = any(
        abs(privacy_map[name] - continuous_map[name]) > 1e-6
        for name in privacy_map
    )
    return privacy_map, quantization_observed, map_quantization_observed


def approx(a: float, b: float, tol: float = 5.1e-7) -> bool:
    return abs(a - b) <= tol


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Independent Python oracle for reduced 5G-AKA privacy-map rows."
    )
    parser.add_argument("--levels", type=int, default=101)
    parser.add_argument("--sigma-decimals", type=int, default=2)
    args = parser.parse_args()
    if args.levels < 2:
        parser.error("--levels must be at least 2")

    suffix = f"lvl{args.levels}_d{args.sigma_decimals}"
    trace_path = TABLES / f"reduced_5gaka_trace_{suffix}.csv"
    rows = read_csv(trace_path)

    mismatches: list[dict[str, object]] = []
    quantization_witness = False
    map_quantization_witness = False
    for row in rows:
        oracle, row_quantized, row_map_quantized = oracle_privacy_map(
            row, args.levels
        )
        quantization_witness = quantization_witness or row_quantized
        map_quantization_witness = map_quantization_witness or row_map_quantized
        if not (
            approx(oracle["UE_A"], float(row["mu_ue_a"]))
            and approx(oracle["UE_B"], float(row["mu_ue_b"]))
        ):
            mismatches.append(
                {
                    "world": row["world"],
                    "step_name": row["step_name"],
                    "oracle": oracle,
                    "reported": {
                        "UE_A": float(row["mu_ue_a"]),
                        "UE_B": float(row["mu_ue_b"]),
                    },
                }
            )

    if not quantization_witness:
        mismatches.append(
            {
                "kind": "non_vacuity",
                "detail": "no Gaussian component changed under membership-grid quantization",
            }
        )
    if not map_quantization_witness:
        mismatches.append(
            {
                "kind": "map_non_vacuity",
                "detail": (
                    "no normalized privacy map differed from its continuous-map "
                    "control"
                ),
            }
        )

    VERIFY_RESULTS.mkdir(parents=True, exist_ok=True)
    report = {
        "suffix": suffix,
        "trace": str(trace_path),
        "rows_checked": len(rows),
        "quantization_witness": quantization_witness,
        "map_quantization_witness": map_quantization_witness,
        "mismatches": mismatches,
        "status": "pass" if not mismatches else "fail",
    }
    report_path = VERIFY_RESULTS / f"reduced_5gaka_oracle_report_{suffix}.json"
    report_path.write_text(json.dumps(report, indent=2, sort_keys=True), encoding="utf-8")
    print(f"oracle_report={report_path}")
    print(f"rows_checked={len(rows)}")
    print(f"mismatches={len(mismatches)}")
    if mismatches:
        raise SystemExit("oracle mismatch detected")


if __name__ == "__main__":
    main()
