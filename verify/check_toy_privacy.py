#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import json
import math
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT / "results" / "tables"
VERIFY_RESULTS = ROOT / "verify" / "results"
TRACE_CANDIDATES = (64.0, 96.0, 128.0, 192.0)
BUDGET_CANDIDATES = (96.0, 160.0)
ALPHA = 0.5


def run_cmd(cmd: list[str]) -> None:
    proc = subprocess.run(
        cmd, cwd=str(ROOT), text=True, capture_output=True
    )
    if proc.returncode != 0:
        raise SystemExit(
            f"command failed ({proc.returncode}): {' '.join(cmd)}\n"
            f"{proc.stdout}{proc.stderr}"
        )


def read_csv(path: Path) -> list[dict[str, str]]:
    if not path.is_file():
        raise SystemExit(f"required toy artifact is missing: {path}")
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def approx(a: float, b: float, tolerance: float = 5.1e-7) -> bool:
    return abs(a - b) <= tolerance


def gaussian_membership(x: float, mean: float, sigma: float) -> float:
    delta = x - mean
    return math.exp(-(delta * delta) / (2.0 * sigma * sigma))


def quantize_membership(value: float, levels: int) -> float:
    scale = levels - 1
    level = math.floor(value * scale + 0.5)
    return min(scale, max(0, level)) / scale


def privacy_map(
    mean: float,
    sigma: float,
    candidates: tuple[float, ...],
    levels: int,
    quantized: bool,
) -> list[float]:
    values = [gaussian_membership(candidate, mean, sigma) for candidate in candidates]
    if quantized:
        values = [quantize_membership(value, levels) for value in values]
    maximum = max(values) if values else 0.0
    if maximum <= 0.0:
        return [0.0 for _ in values]
    return [value / maximum for value in values]


def metric_values(scores: list[float], domain_size: int) -> tuple[int, float, float]:
    support = sum(score >= ALPHA for score in scores)
    hartley = math.log2(support) if support > 0 else float("-inf")
    normalized = hartley / math.log2(domain_size) if support > 0 else 0.0
    return support, hartley, normalized


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Independently verify the finite-grid toy privacy artifacts."
    )
    parser.add_argument("--levels", type=int, default=101)
    parser.add_argument("--sigma-decimals", type=int, default=2)
    parser.add_argument("--skip-run", action="store_true")
    args = parser.parse_args()
    if args.levels < 2:
        parser.error("--levels must be at least 2")
    if args.sigma_decimals < 0:
        parser.error("--sigma-decimals must be non-negative")

    suffix = f"lvl{args.levels}_d{args.sigma_decimals}"
    if not args.skip_run:
        run_cmd(
            [
                sys.executable,
                "scripts/run_toy_privacy_experiments.py",
                "--levels",
                str(args.levels),
                "--sigma-decimals",
                str(args.sigma_decimals),
            ]
        )

    trace_path = TABLES / f"toy_privacy_trace_{suffix}.csv"
    budget_path = TABLES / f"toy_privacy_budget_{suffix}.csv"
    trace_rows = read_csv(trace_path)
    budget_rows = read_csv(budget_path)
    checks: list[dict[str, object]] = []

    def check(name: str, condition: bool, **values: object) -> None:
        checks.append({"name": name, "passed": condition, "values": values})

    check("trace:row_count", len(trace_rows) == 6, actual=len(trace_rows))
    check("budget:row_count", len(budget_rows) == 11, actual=len(budget_rows))

    grid_witness = False
    for row in trace_rows:
        oracle = privacy_map(
            float(row["posterior_mean"]),
            float(row["posterior_sigma"]),
            TRACE_CANDIDATES,
            args.levels,
            quantized=True,
        )
        continuous = privacy_map(
            float(row["posterior_mean"]),
            float(row["posterior_sigma"]),
            TRACE_CANDIDATES,
            args.levels,
            quantized=False,
        )
        reported = [
            float(row["mu_ue_a"]),
            float(row["mu_ue_b"]),
            float(row["mu_ue_c"]),
            float(row["mu_ue_d"]),
        ]
        grid_witness = grid_witness or any(
            abs(grid_value - continuous_value) > 1e-6
            for grid_value, continuous_value in zip(oracle, continuous)
        )
        support, hartley, normalized = metric_values(oracle, len(oracle))
        check(
            f"trace:oracle:{row['session']}",
            all(
                approx(expected, actual)
                for expected, actual in zip(oracle, reported)
            ),
            expected=oracle,
            actual=reported,
        )
        check(
            f"trace:metrics:{row['session']}",
            int(row["a_eff"]) == support
            and approx(float(row["h_priv"]), hartley)
            and approx(float(row["a_norm"]), normalized)
            and int(row["unlinkable"]) == int(support >= 2),
            support=support,
            hartley=hartley,
            normalized=normalized,
        )

    for row in budget_rows:
        oracle = privacy_map(
            float(row["final_mean"]),
            float(row["final_sigma"]),
            BUDGET_CANDIDATES,
            args.levels,
            quantized=True,
        )
        continuous = privacy_map(
            float(row["final_mean"]),
            float(row["final_sigma"]),
            BUDGET_CANDIDATES,
            args.levels,
            quantized=False,
        )
        reported = [
            float(row["final_mu_true"]),
            float(row["final_mu_alt"]),
        ]
        grid_witness = grid_witness or any(
            abs(grid_value - continuous_value) > 1e-6
            for grid_value, continuous_value in zip(oracle, continuous)
        )
        support, hartley, normalized = metric_values(oracle, len(oracle))
        check(
            f"budget:oracle:{row['noise_sigma']}",
            all(
                approx(expected, actual)
                for expected, actual in zip(oracle, reported)
            ),
            expected=oracle,
            actual=reported,
        )
        check(
            f"budget:metrics:{row['noise_sigma']}",
            int(row["a_eff_final"]) == support
            and approx(float(row["h_priv_final"]), hartley)
            and approx(float(row["a_norm_final"]), normalized)
            and int(row["unlinkable_final"]) == int(support >= 2),
            support=support,
            hartley=hartley,
            normalized=normalized,
        )

    finite_taus = [
        int(row["tau_priv"])
        for row in budget_rows
        if int(row["tau_priv"]) >= 0
    ]
    check(
        "budget:tau_monotone",
        all(a >= b for a, b in zip(finite_taus, finite_taus[1:])),
        finite_taus=finite_taus,
    )
    check(
        "grid_non_vacuity",
        grid_witness,
        detail="at least one normalized map differs from its continuous control",
    )

    status = "pass" if all(item["passed"] for item in checks) else "fail"
    report = {
        "status": status,
        "configuration": {
            "levels": args.levels,
            "sigma_decimals": args.sigma_decimals,
        },
        "files": {"trace": str(trace_path), "budget": str(budget_path)},
        "grid_quantization_witness": grid_witness,
        "checks": checks,
        "summary": {
            "total": len(checks),
            "failed": sum(not item["passed"] for item in checks),
        },
    }
    VERIFY_RESULTS.mkdir(parents=True, exist_ok=True)
    report_path = VERIFY_RESULTS / f"toy_privacy_report_{suffix}.json"
    report_path.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(f"toy_report={report_path}")
    print(f"checks_total={len(checks)}")
    print(f"checks_failed={report['summary']['failed']}")
    if status != "pass":
        raise SystemExit(f"toy privacy verification failed; see {report_path}")


if __name__ == "__main__":
    main()
