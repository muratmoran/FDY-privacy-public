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
CANDIDATES = (
    (80.0, 96.0),
    (128.0, 128.0),
    (176.0, 160.0),
)


def run_cmd(cmd: list[str], cwd: Path) -> None:
    proc = subprocess.run(cmd, cwd=str(cwd), text=True, capture_output=True)
    if proc.returncode != 0:
        raise SystemExit(
            f"command failed ({proc.returncode}): {' '.join(cmd)}\n"
            f"{proc.stdout}{proc.stderr}"
        )


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def approx(a: float, b: float, tol: float = 5.1e-7) -> bool:
    return abs(a - b) <= tol


def f(row: dict[str, str], key: str) -> float:
    return float(row[key])


def i(row: dict[str, str], key: str) -> int:
    return int(row[key])


def support(row: dict[str, str], alpha: float) -> int:
    return sum(
        1
        for key in ("mu_ue_a", "mu_ue_b", "mu_ue_c")
        if float(row[key]) >= alpha
    )


def gaussian_membership(x: float, mean: float, sigma: float) -> float:
    delta = x - mean
    return math.exp(-(delta * delta) / (2.0 * sigma * sigma))


def quantize_membership(value: float, levels: int) -> float:
    scale = levels - 1
    level = math.floor(value * scale + 0.5)
    return min(scale, max(0, level)) / scale


def normalize(values: list[float]) -> list[float]:
    maximum = max(values) if values else 0.0
    if maximum <= 0.0:
        return [0.0 for _ in values]
    return [value / maximum for value in values]


def oracle_trace_map(
    row: dict[str, str], levels: int, quantized: bool
) -> list[float]:
    concealed_mean = f(row, "target_concealed_mean")
    concealed_sigma = f(row, "target_concealed_sigma")
    response_mean = f(row, "target_response_mean")
    response_sigma = f(row, "target_response_sigma")
    raw_scores = []
    for concealed_fp, response_fp in CANDIDATES:
        concealed_mu = gaussian_membership(
            concealed_fp, concealed_mean, concealed_sigma
        )
        response_mu = gaussian_membership(
            response_fp, response_mean, response_sigma
        )
        if quantized:
            concealed_mu = quantize_membership(concealed_mu, levels)
            response_mu = quantize_membership(response_mu, levels)
        raw_scores.append(concealed_mu * response_mu)
    return normalize(raw_scores)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Check the reduced 5G-AKA three-candidate executable model."
    )
    parser.add_argument("--levels", type=int, default=101)
    parser.add_argument("--sigma-decimals", type=int, default=2)
    parser.add_argument("--alpha", type=float, default=0.5)
    parser.add_argument("--skip-run", action="store_true")
    args = parser.parse_args()
    if args.levels < 2:
        parser.error("--levels must be at least 2")

    suffix = f"lvl{args.levels}_d{args.sigma_decimals}"
    if not args.skip_run:
        run_cmd(
            [
                sys.executable,
                "scripts/run_reduced_5gaka_multicandidate_experiments.py",
                "--levels",
                str(args.levels),
                "--sigma-decimals",
                str(args.sigma_decimals),
            ],
            ROOT,
        )

    trace_rows = read_csv(TABLES / f"reduced_5gaka_multicandidate_trace_{suffix}.csv")
    summary_rows = read_csv(TABLES / f"reduced_5gaka_multicandidate_summary_{suffix}.csv")
    budget_rows = read_csv(TABLES / f"reduced_5gaka_multicandidate_budget_{suffix}.csv")

    checks: list[dict[str, object]] = []

    def check(name: str, condition: bool, **values: object) -> None:
        checks.append({"name": name, "passed": condition, "values": values})

    grid_witness = False
    for row in trace_rows:
        oracle = oracle_trace_map(row, args.levels, quantized=True)
        continuous = oracle_trace_map(row, args.levels, quantized=False)
        reported = [
            f(row, "mu_ue_a"),
            f(row, "mu_ue_b"),
            f(row, "mu_ue_c"),
        ]
        grid_witness = grid_witness or any(
            abs(grid_value - continuous_value) > 1e-6
            for grid_value, continuous_value in zip(oracle, continuous)
        )
        check(
            f"trace_oracle:{row['world']}:{row['step']}",
            all(
                approx(expected, actual)
                for expected, actual in zip(oracle, reported)
            ),
            expected=oracle,
            actual=reported,
        )
    check(
        "trace_oracle:grid_non_vacuity",
        grid_witness,
        detail="at least one normalized map differs from its continuous control",
    )

    # Metric consistency.
    for row in summary_rows:
        supp = support(row, args.alpha)
        h_priv = math.log2(supp) if supp > 0 else float("-inf")
        a_norm = h_priv / math.log2(3.0) if supp > 0 else 0.0
        check(
            f"summary:{row['world']}:{row['mode']}",
            supp == i(row, "a_eff")
            and approx(f(row, "h_priv"), h_priv)
            and approx(f(row, "a_norm"), a_norm)
            and i(row, "unlinkable") == int(supp >= 3),
            support=supp,
        )

    for row in budget_rows:
        supp = support(
            {
                "mu_ue_a": row["mu_ue_a"],
                "mu_ue_b": row["mu_ue_b"],
                "mu_ue_c": row["mu_ue_c"],
            },
            args.alpha,
        )
        check(
            f"budget:{row['world']}",
            supp == i(row, "a_eff_final")
            and i(row, "unlinkable_final") == int(supp >= 3),
            support=supp,
        )

    by_world_mode = {(row["world"], row["mode"]): row for row in summary_rows}
    for world in ("hidden_a", "hidden_b", "hidden_c"):
        public = by_world_mode[(world, "public_only")]
        leaky = by_world_mode[(world, "leaky")]
        check(
            f"public_only:{world}",
            all(f(public, key) >= args.alpha for key in ("mu_ue_a", "mu_ue_b", "mu_ue_c"))
            and i(public, "a_eff") == 3
            and i(public, "unlinkable") == 1,
            mu_ue_a=f(public, "mu_ue_a"),
            mu_ue_b=f(public, "mu_ue_b"),
            mu_ue_c=f(public, "mu_ue_c"),
        )
        check(
            f"leaky_contracts:{world}",
            i(leaky, "a_eff") <= i(public, "a_eff"),
            leaky_support=i(leaky, "a_eff"),
            public_support=i(public, "a_eff"),
        )

    hidden_b = by_world_mode[("hidden_b", "leaky")]
    check(
        "center_world_symmetry",
        approx(f(hidden_b, "mu_ue_a"), f(hidden_b, "mu_ue_c")),
        mu_ue_a=f(hidden_b, "mu_ue_a"),
        mu_ue_c=f(hidden_b, "mu_ue_c"),
    )

    hidden_a = by_world_mode[("hidden_a", "leaky")]
    hidden_c = by_world_mode[("hidden_c", "leaky")]
    check(
        "outer_world_mirror",
        approx(f(hidden_a, "mu_ue_a"), f(hidden_c, "mu_ue_c"))
        and approx(f(hidden_a, "mu_ue_b"), f(hidden_c, "mu_ue_b"))
        and approx(f(hidden_a, "mu_ue_c"), f(hidden_c, "mu_ue_a")),
        hidden_a={
            "mu_ue_a": f(hidden_a, "mu_ue_a"),
            "mu_ue_b": f(hidden_a, "mu_ue_b"),
            "mu_ue_c": f(hidden_a, "mu_ue_c"),
        },
        hidden_c={
            "mu_ue_a": f(hidden_c, "mu_ue_a"),
            "mu_ue_b": f(hidden_c, "mu_ue_b"),
            "mu_ue_c": f(hidden_c, "mu_ue_c"),
        },
    )

    trace_counts = {}
    for world in ("hidden_a", "hidden_b", "hidden_c"):
        count = sum(1 for row in trace_rows if row["world"] == world)
        trace_counts[world] = count
        check(f"trace_len:{world}", count == 10, count=count)

    report = {
        "status": "pass" if all(check["passed"] for check in checks) else "fail",
        "configuration": {
            "levels": args.levels,
            "sigma_decimals": args.sigma_decimals,
        },
        "grid_quantization_witness": grid_witness,
        "checks": checks,
        "trace_counts": trace_counts,
    }
    VERIFY_RESULTS.mkdir(parents=True, exist_ok=True)
    report_path = VERIFY_RESULTS / f"reduced_5gaka_multicandidate_report_{suffix}.json"
    report_path.write_text(json.dumps(report, indent=2, sort_keys=True), encoding="utf-8")
    print(f"multicandidate_report={report_path}")
    print(f"checks_total={len(checks)}")
    print(f"checks_failed={sum(1 for check in checks if not check['passed'])}")
    if report["status"] != "pass":
        raise SystemExit("multicandidate verification failed")


if __name__ == "__main__":
    main()
