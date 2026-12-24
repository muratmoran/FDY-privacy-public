#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT / "results" / "tables"
EXPECTED = ROOT / "verify" / "expected"

SUMMARY_KEYS = {
    ("same_user", "public_only"),
    ("same_user", "leaky"),
    ("different_user", "public_only"),
    ("different_user", "leaky"),
}
ABLATION_KEYS = {
    (world, mode)
    for world in ("same_user", "different_user")
    for mode in ("public_only", "concealed_only", "response_only", "both")
}
TRACE_KEYS = {
    (world, step)
    for world in ("same_user", "different_user")
    for step in ("s2_leak_concealed_id", "s2_leak_response")
}
MURPHI_KEYS = {
    "paired_safe",
    "paired_concealed_only",
    "paired_response_only",
    "paired_leaky",
}


def parse_int(value: str) -> int:
    return int(value)


def parse_float(value: str) -> float:
    return float(value)


def read_csv(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        raise SystemExit(f"required snapshot source is missing: {path}")
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def require_keys(
    actual: set[tuple[str, ...]] | set[str],
    expected: set[tuple[str, ...]] | set[str],
    label: str,
) -> None:
    if actual != expected:
        missing = sorted(expected - actual)
        extra = sorted(actual - expected)
        raise SystemExit(
            f"{label} key mismatch; missing={missing!r}, extra={extra!r}"
        )


def score_snapshot(
    rows: list[dict[str, str]], expected_keys: set[tuple[str, str]], label: str
) -> dict[str, dict[str, float | int]]:
    keyed = {(row["world"], row["mode"]): row for row in rows}
    require_keys(set(keyed), expected_keys, label)
    return {
        f"{world}|{mode}": {
            "a_eff": parse_int(row["a_eff"]),
            "mu_ue_a": parse_float(row["mu_ue_a"]),
            "mu_ue_b": parse_float(row["mu_ue_b"]),
            "unlinkable": parse_int(row["unlinkable"]),
        }
        for (world, mode), row in sorted(keyed.items())
    }


def budget_snapshot(
    rows: list[dict[str, str]],
) -> dict[str, dict[str, int]]:
    keyed = {(row["world"], row["mode"]): row for row in rows}
    require_keys(set(keyed), ABLATION_KEYS, "ablation budget")
    return {
        f"{world}|{mode}": {
            "final_session": parse_int(row["final_session"]),
            "tau_priv": parse_int(row["tau_priv"]),
            "unlinkable_final": parse_int(row["unlinkable_final"]),
        }
        for (world, mode), row in sorted(keyed.items())
    }


def trace_snapshot(
    rows: list[dict[str, str]],
) -> dict[str, dict[str, float | int]]:
    selected = {
        (row["world"], row["step_name"]): row
        for row in rows
        if (row["world"], row["step_name"]) in TRACE_KEYS
    }
    require_keys(set(selected), TRACE_KEYS, "trace witness")
    return {
        f"{world}|{step_name}": {
            "mu_ue_a": parse_float(row["mu_ue_a"]),
            "mu_ue_b": parse_float(row["mu_ue_b"]),
            "unlinkable": parse_int(row["unlinkable"]),
        }
        for (world, step_name), row in sorted(selected.items())
    }


def murphi_snapshot(
    rows: list[dict[str, str]],
) -> dict[str, dict[str, str | int]]:
    keyed = {row["model"]: row for row in rows}
    require_keys(set(keyed), MURPHI_KEYS, "paired Murphi")
    return {
        model: {
            "invariant": row["invariant"],
            "rules": parse_int(row["rules"]),
            "states": parse_int(row["states"]),
            "status": row["status"],
        }
        for model, row in sorted(keyed.items())
    }


def write_snapshot(levels: int, sigma_decimals: int) -> Path:
    suffix = f"lvl{levels}_d{sigma_decimals}"
    summary_path = TABLES / f"reduced_5gaka_summary_{suffix}.csv"
    ablation_summary_path = (
        TABLES / f"reduced_5gaka_ablation_summary_{suffix}.csv"
    )
    ablation_budget_path = (
        TABLES / f"reduced_5gaka_ablation_budget_{suffix}.csv"
    )
    trace_path = TABLES / f"reduced_5gaka_trace_{suffix}.csv"
    murphi_path = TABLES / "reduced_5gaka_pair_murphi_summary.csv"

    snapshot = {
        "_meta": {
            "levels": levels,
            "sigma_decimals": sigma_decimals,
            "score_semantics": (
                "quantize component memberships, multiply, then max-normalize"
            ),
            "paired_murphi": "fixed lvl101_d2 qualitative cross-check",
        },
        "ablation_budget": budget_snapshot(read_csv(ablation_budget_path)),
        "ablation_summary": score_snapshot(
            read_csv(ablation_summary_path), ABLATION_KEYS, "ablation summary"
        ),
        "murphi": murphi_snapshot(read_csv(murphi_path)),
        "summary": score_snapshot(
            read_csv(summary_path), SUMMARY_KEYS, "summary"
        ),
        "trace": trace_snapshot(read_csv(trace_path)),
    }

    EXPECTED.mkdir(parents=True, exist_ok=True)
    output = EXPECTED / f"reduced_5gaka_snapshot_{suffix}.json"
    output.write_text(
        json.dumps(snapshot, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return output


def parse_int_list(text: str, label: str) -> list[int]:
    values = [int(token.strip()) for token in text.split(",") if token.strip()]
    if not values:
        raise SystemExit(f"{label} must contain at least one integer")
    return values


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Regenerate reviewed reduced 5G-AKA regression snapshots from "
            "configuration-suffixed CSV artifacts."
        )
    )
    parser.add_argument("--levels", default="101,255")
    parser.add_argument("--sigma-decimals", default="2,4")
    args = parser.parse_args()

    levels = parse_int_list(args.levels, "--levels")
    sigma_decimals = parse_int_list(
        args.sigma_decimals, "--sigma-decimals"
    )
    for level in levels:
        if level < 2:
            parser.error("--levels values must be at least 2")
    for decimals in sigma_decimals:
        if decimals < 0:
            parser.error("--sigma-decimals values must be non-negative")

    for level in levels:
        for decimals in sigma_decimals:
            print(f"snapshot={write_snapshot(level, decimals)}")


if __name__ == "__main__":
    main()
