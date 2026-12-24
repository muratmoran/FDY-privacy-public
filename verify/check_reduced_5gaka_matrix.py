#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import itertools
import json
import math
import subprocess
import sys
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT / "results" / "tables"
VERIFY_DIR = ROOT / "verify"
VERIFY_RESULTS = VERIFY_DIR / "results"
VERIFY_EXPECTED = VERIFY_DIR / "expected"

DEFAULT_LEVELS = "101,255"
DEFAULT_SIGMA_DECIMALS = "2,4"

Config = tuple[int, int]

TABLE_SPECS: dict[str, dict[str, tuple[str, ...] | str]] = {
    "trace": {
        "filename": "reduced_5gaka_trace_{suffix}.csv",
        "keys": ("world", "step"),
        "required": (
            "world",
            "hidden_subscriber",
            "step",
            "session",
            "step_name",
            "step_class",
            "visible_class",
            "mu_ue_a",
            "mu_ue_b",
            "a_eff",
            "h_priv",
            "a_norm",
            "unlinkable",
        ),
        "exact": (
            "hidden_subscriber",
            "session",
            "step_name",
            "step_class",
            "visible_class",
            "a_eff",
            "h_priv",
            "a_norm",
            "unlinkable",
        ),
    },
    "summary": {
        "filename": "reduced_5gaka_summary_{suffix}.csv",
        "keys": ("world", "mode"),
        "required": (
            "world",
            "mode",
            "hidden_subscriber",
            "target_concealed_noise",
            "target_response_noise",
            "mu_ue_a",
            "mu_ue_b",
            "a_eff",
            "h_priv",
            "a_norm",
            "unlinkable",
        ),
        "exact": (
            "hidden_subscriber",
            "target_concealed_noise",
            "target_response_noise",
            "a_eff",
            "h_priv",
            "a_norm",
            "unlinkable",
        ),
    },
    "budget": {
        "filename": "reduced_5gaka_budget_{suffix}.csv",
        "keys": ("world", "target_concealed_noise", "target_response_noise"),
        "required": (
            "world",
            "hidden_subscriber",
            "target_concealed_noise",
            "target_response_noise",
            "max_sessions",
            "tau_priv",
            "final_session",
            "mu_ue_a",
            "mu_ue_b",
            "a_eff_final",
            "h_priv_final",
            "a_norm_final",
            "unlinkable_final",
        ),
        "exact": (
            "hidden_subscriber",
            "max_sessions",
            "tau_priv",
            "final_session",
            "a_eff_final",
            "h_priv_final",
            "a_norm_final",
            "unlinkable_final",
        ),
    },
    "ablation_summary": {
        "filename": "reduced_5gaka_ablation_summary_{suffix}.csv",
        "keys": ("world", "mode"),
        "required": (
            "world",
            "mode",
            "hidden_subscriber",
            "target_concealed_noise",
            "target_response_noise",
            "mu_ue_a",
            "mu_ue_b",
            "a_eff",
            "h_priv",
            "a_norm",
            "unlinkable",
        ),
        "exact": (
            "hidden_subscriber",
            "target_concealed_noise",
            "target_response_noise",
            "a_eff",
            "h_priv",
            "a_norm",
            "unlinkable",
        ),
    },
    "ablation_budget": {
        "filename": "reduced_5gaka_ablation_budget_{suffix}.csv",
        "keys": ("world", "mode"),
        "required": (
            "world",
            "mode",
            "hidden_subscriber",
            "target_concealed_noise",
            "target_response_noise",
            "max_sessions",
            "tau_priv",
            "final_session",
            "mu_ue_a",
            "mu_ue_b",
            "a_eff_final",
            "h_priv_final",
            "a_norm_final",
            "unlinkable_final",
        ),
        "exact": (
            "hidden_subscriber",
            "target_concealed_noise",
            "target_response_noise",
            "max_sessions",
            "tau_priv",
            "final_session",
            "a_eff_final",
            "h_priv_final",
            "a_norm_final",
            "unlinkable_final",
        ),
    },
    "response_boundary": {
        "filename": "reduced_5gaka_response_boundary_{suffix}.csv",
        "keys": ("mode", "response_noise"),
        "required": (
            "mode",
            "alpha",
            "response_noise",
            "mu_alt",
            "a_eff",
            "unlinkable",
            "tau_priv",
        ),
        "exact": ("alpha", "a_eff", "unlinkable", "tau_priv"),
    },
    "alpha_sensitivity": {
        "filename": "reduced_5gaka_alpha_sensitivity_{suffix}.csv",
        "keys": ("mode", "alpha"),
        "required": (
            "alpha",
            "mode",
            "mu_alt",
            "a_eff",
            "unlinkable",
            "tau_priv",
        ),
        "exact": ("a_eff", "unlinkable", "tau_priv"),
    },
}

CORE_INVARIANT_TABLES = {
    "trace",
    "summary",
    "budget",
    "ablation_summary",
    "ablation_budget",
}
SENSITIVITY_TABLES = {"response_boundary", "alpha_sensitivity"}


def suffix_for(config: Config) -> str:
    levels, sigma_decimals = config
    return f"lvl{levels}_d{sigma_decimals}"


def run_cmd(cmd: list[str], cwd: Path) -> None:
    proc = subprocess.run(cmd, cwd=str(cwd), text=True, capture_output=True)
    text = proc.stdout + proc.stderr
    if proc.returncode != 0:
        raise SystemExit(
            f"command failed ({proc.returncode}): {' '.join(cmd)}\n{text}"
        )
    if text:
        print(text, end="")


def parse_int_list(spec: str, label: str, minimum: int) -> list[int]:
    values: list[int] = []
    for raw_token in spec.split(","):
        token = raw_token.strip()
        if not token:
            raise argparse.ArgumentTypeError(f"{label} contains an empty value")
        try:
            value = int(token)
        except ValueError as exc:
            raise argparse.ArgumentTypeError(
                f"{label} value {token!r} is not an integer"
            ) from exc
        if value < minimum:
            raise argparse.ArgumentTypeError(
                f"{label} values must be at least {minimum}; got {value}"
            )
        if value not in values:
            values.append(value)
    if not values:
        raise argparse.ArgumentTypeError(f"{label} must not be empty")
    return values


def parse_pairs(spec: str) -> list[Config]:
    configs: list[Config] = []
    for raw_token in spec.split(","):
        token = raw_token.strip()
        if not token:
            raise argparse.ArgumentTypeError("--pairs contains an empty value")
        parts = token.split(":")
        if len(parts) != 2:
            raise argparse.ArgumentTypeError(
                f"pair {token!r} must have the form levels:sigma_decimals"
            )
        try:
            config = (int(parts[0]), int(parts[1]))
        except ValueError as exc:
            raise argparse.ArgumentTypeError(
                f"pair {token!r} must contain integers"
            ) from exc
        if config[0] < 2:
            raise argparse.ArgumentTypeError(
                f"membership levels must be at least 2; got {config[0]}"
            )
        if config[1] < 0:
            raise argparse.ArgumentTypeError(
                f"sigma decimals must be non-negative; got {config[1]}"
            )
        if config not in configs:
            configs.append(config)
    if len(configs) < 2:
        raise argparse.ArgumentTypeError(
            "the matrix requires at least two distinct configurations"
        )
    return configs


def select_configs(
    parser: argparse.ArgumentParser, args: argparse.Namespace
) -> tuple[list[Config], dict[str, object]]:
    if args.pairs is not None:
        if args.levels is not None or args.sigma_decimals is not None:
            parser.error("--pairs cannot be combined with --levels or --sigma-decimals")
        try:
            configs = parse_pairs(args.pairs)
        except argparse.ArgumentTypeError as exc:
            parser.error(str(exc))
        return configs, {"mode": "explicit_pairs", "pairs": args.pairs}

    try:
        levels = parse_int_list(
            args.levels or DEFAULT_LEVELS, "--levels", minimum=2
        )
        sigma_decimals = parse_int_list(
            args.sigma_decimals or DEFAULT_SIGMA_DECIMALS,
            "--sigma-decimals",
            minimum=0,
        )
    except argparse.ArgumentTypeError as exc:
        parser.error(str(exc))

    configs = [
        (levels_value, decimals_value)
        for decimals_value in sigma_decimals
        for levels_value in levels
    ]
    if len(configs) < 2:
        parser.error("the matrix requires at least two distinct configurations")
    return configs, {
        "mode": "cartesian",
        "levels": levels,
        "sigma_decimals": sigma_decimals,
    }


def load_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"cannot read valid JSON from {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise ValueError(f"expected a JSON object in {path}")
    return value


def report_matches_config(report: dict[str, Any], config: Config) -> bool:
    report_args = report.get("args")
    if not isinstance(report_args, dict):
        return False
    try:
        actual = (
            int(report_args["levels"]),
            int(report_args["sigma_decimals"]),
        )
    except (KeyError, TypeError, ValueError):
        return False
    return actual == config


def preserve_per_config_verification_report(config: Config) -> None:
    """Preserve check_reduced_5gaka.py's legacy unsuffixed report per config."""
    suffix = suffix_for(config)
    generic_path = VERIFY_RESULTS / "reduced_5gaka_verification_report.json"
    suffixed_path = (
        VERIFY_RESULTS / f"reduced_5gaka_verification_report_{suffix}.json"
    )

    candidates = [generic_path, suffixed_path]
    errors: list[str] = []
    for candidate in candidates:
        if not candidate.exists():
            errors.append(f"missing {candidate}")
            continue
        try:
            report = load_json(candidate)
        except ValueError as exc:
            errors.append(str(exc))
            continue
        if not report_matches_config(report, config):
            errors.append(f"{candidate} does not describe {suffix}")
            continue
        if report.get("status") != "pass":
            errors.append(f"{candidate} does not have status=pass")
            continue
        if candidate != suffixed_path:
            suffixed_path.write_text(
                json.dumps(report, indent=2, sort_keys=True) + "\n",
                encoding="utf-8",
            )
        return

    raise SystemExit(
        f"per-config verification report unavailable for {suffix}: "
        + "; ".join(errors)
    )


def run_config(config: Config) -> None:
    levels, sigma_decimals = config
    run_cmd(
        [
            sys.executable,
            "verify/check_reduced_5gaka.py",
            "--levels",
            str(levels),
            "--sigma-decimals",
            str(sigma_decimals),
        ],
        ROOT,
    )
    preserve_per_config_verification_report(config)
    run_cmd(
        [
            sys.executable,
            "verify/reduced_5gaka_oracle.py",
            "--levels",
            str(levels),
            "--sigma-decimals",
            str(sigma_decimals),
        ],
        ROOT,
    )


def read_csv_artifact(
    path: Path,
    key_fields: tuple[str, ...],
    required_fields: tuple[str, ...],
) -> dict[str, Any]:
    try:
        with path.open(newline="", encoding="utf-8") as handle:
            reader = csv.DictReader(handle)
            fieldnames = tuple(reader.fieldnames or ())
            rows = list(reader)
    except OSError as exc:
        raise ValueError(f"cannot read {path}: {exc}") from exc

    if not fieldnames:
        raise ValueError(f"{path} has no CSV header")
    missing_fields = sorted(set(required_fields) - set(fieldnames))
    if missing_fields:
        raise ValueError(
            f"{path} is missing required columns: {', '.join(missing_fields)}"
        )
    if not rows:
        raise ValueError(f"{path} contains no data rows")

    by_key: dict[tuple[str, ...], dict[str, str]] = {}
    duplicate_keys: list[tuple[str, ...]] = []
    for row in rows:
        key = tuple(row[field] for field in key_fields)
        if key in by_key:
            duplicate_keys.append(key)
        by_key[key] = row
    if duplicate_keys:
        rendered = ", ".join(repr(key) for key in duplicate_keys[:5])
        raise ValueError(f"{path} contains duplicate row keys: {rendered}")

    return {
        "path": str(path),
        "fieldnames": fieldnames,
        "rows": rows,
        "by_key": by_key,
        "key_fields": key_fields,
    }


def config_artifact_paths(config: Config) -> dict[str, Path]:
    suffix = suffix_for(config)
    paths = {
        name: TABLES / str(spec["filename"]).format(suffix=suffix)
        for name, spec in TABLE_SPECS.items()
    }
    paths.update(
        {
            "snapshot": (
                VERIFY_EXPECTED / f"reduced_5gaka_snapshot_{suffix}.json"
            ),
            "verification_report": (
                VERIFY_RESULTS
                / f"reduced_5gaka_verification_report_{suffix}.json"
            ),
            "oracle_report": (
                VERIFY_RESULTS / f"reduced_5gaka_oracle_report_{suffix}.json"
            ),
        }
    )
    return paths


def validate_config_artifacts(
    config: Config,
) -> tuple[dict[str, object], dict[str, dict[str, Any]]]:
    suffix = suffix_for(config)
    paths = config_artifact_paths(config)
    errors: list[str] = []
    loaded_tables: dict[str, dict[str, Any]] = {}
    row_counts: dict[str, int] = {}

    missing = [str(path) for path in paths.values() if not path.is_file()]
    if missing:
        errors.append("missing files: " + ", ".join(missing))

    for name, spec in TABLE_SPECS.items():
        path = paths[name]
        if not path.is_file():
            continue
        try:
            artifact = read_csv_artifact(
                path,
                tuple(spec["keys"]),
                tuple(spec["required"]),
            )
        except ValueError as exc:
            errors.append(str(exc))
            continue
        loaded_tables[name] = artifact
        row_counts[name] = len(artifact["rows"])

    snapshot_path = paths["snapshot"]
    if snapshot_path.is_file():
        try:
            snapshot = load_json(snapshot_path)
            required_sections = {
                "summary",
                "ablation_summary",
                "ablation_budget",
                "trace",
            }
            missing_sections = sorted(required_sections - set(snapshot))
            if missing_sections:
                errors.append(
                    f"{snapshot_path} is missing sections: "
                    + ", ".join(missing_sections)
                )
            metadata = snapshot.get("_meta")
            if not isinstance(metadata, dict) or (
                metadata.get("levels"),
                metadata.get("sigma_decimals"),
            ) != config:
                errors.append(
                    f"{snapshot_path} has missing or inconsistent "
                    "configuration metadata"
                )
        except ValueError as exc:
            errors.append(str(exc))

    verification_path = paths["verification_report"]
    if verification_path.is_file():
        try:
            verification_report = load_json(verification_path)
            if not report_matches_config(verification_report, config):
                errors.append(
                    f"{verification_path} does not describe configuration {suffix}"
                )
            if verification_report.get("status") != "pass":
                errors.append(f"{verification_path} does not have status=pass")
        except ValueError as exc:
            errors.append(str(exc))

    oracle_path = paths["oracle_report"]
    if oracle_path.is_file():
        try:
            oracle_report = load_json(oracle_path)
            if oracle_report.get("suffix") != suffix:
                errors.append(f"{oracle_path} does not describe {suffix}")
            if oracle_report.get("status") != "pass":
                errors.append(f"{oracle_path} does not have status=pass")
            if oracle_report.get("quantization_witness") is not True:
                errors.append(
                    f"{oracle_path} lacks a component-membership "
                    "quantization witness"
                )
            if oracle_report.get("map_quantization_witness") is not True:
                errors.append(
                    f"{oracle_path} lacks a normalized-map quantization witness"
                )
        except ValueError as exc:
            errors.append(str(exc))

    record: dict[str, object] = {
        "levels": config[0],
        "sigma_decimals": config[1],
        "suffix": suffix,
        "status": "pass" if not errors else "fail",
        "files": {name: str(path) for name, path in paths.items()},
        "row_counts": row_counts,
        "errors": errors,
    }
    return record, loaded_tables


def compare_exact_fields(
    reference: dict[tuple[str, ...], dict[str, str]],
    candidate: dict[tuple[str, ...], dict[str, str]],
    fields: tuple[str, ...],
) -> dict[str, object]:
    mismatches: list[dict[str, object]] = []
    for key in sorted(set(reference) & set(candidate)):
        for field in fields:
            reference_value = reference[key][field]
            candidate_value = candidate[key][field]
            if reference_value != candidate_value:
                mismatches.append(
                    {
                        "row_key": list(key),
                        "field": field,
                        "reference": reference_value,
                        "candidate": candidate_value,
                    }
                )
    return {
        "match": not mismatches,
        "mismatch_count": len(mismatches),
        "mismatches": mismatches[:20],
        "mismatches_truncated": max(0, len(mismatches) - 20),
    }


def numeric_delta(
    reference: dict[tuple[str, ...], dict[str, str]],
    candidate: dict[tuple[str, ...], dict[str, str]],
    fields: set[str],
) -> dict[str, object]:
    maximum = 0.0
    maximum_at: dict[str, object] | None = None
    compared = 0
    non_finite_mismatches = 0

    for key in sorted(set(reference) & set(candidate)):
        for field in sorted(fields):
            try:
                reference_value = float(reference[key][field])
                candidate_value = float(candidate[key][field])
            except (KeyError, TypeError, ValueError):
                continue
            if reference_value == candidate_value:
                delta = 0.0
            elif not (
                math.isfinite(reference_value) and math.isfinite(candidate_value)
            ):
                non_finite_mismatches += 1
                continue
            else:
                delta = abs(reference_value - candidate_value)
            compared += 1
            if maximum_at is None or delta > maximum:
                maximum = delta
                maximum_at = {
                    "row_key": list(key),
                    "field": field,
                    "reference": reference_value,
                    "candidate": candidate_value,
                }

    return {
        "fields_compared": compared,
        "max_abs_delta": maximum,
        "max_at": maximum_at,
        "non_finite_mismatches": non_finite_mismatches,
    }


def compare_table(
    name: str,
    reference: dict[str, Any],
    candidate: dict[str, Any],
) -> dict[str, object]:
    reference_keys = set(reference["by_key"])
    candidate_keys = set(candidate["by_key"])
    columns_match = reference["fieldnames"] == candidate["fieldnames"]
    keys_match = reference_keys == candidate_keys
    exact = compare_exact_fields(
        reference["by_key"],
        candidate["by_key"],
        tuple(TABLE_SPECS[name]["exact"]),
    )

    numeric_fields = set(reference["fieldnames"]) & set(candidate["fieldnames"])
    score_fields = {
        field
        for field in numeric_fields
        if field.startswith("mu_") or field == "mu_alt"
    }
    all_numeric_delta = numeric_delta(
        reference["by_key"], candidate["by_key"], numeric_fields
    )
    score_numeric_delta = numeric_delta(
        reference["by_key"], candidate["by_key"], score_fields
    )

    structure_pass = columns_match and keys_match
    exact_fields_match = bool(exact["match"])
    drift_is_diagnostic = name in SENSITIVITY_TABLES
    result: dict[str, object] = {
        "pass": structure_pass
        and (exact_fields_match or drift_is_diagnostic),
        "structure_pass": structure_pass,
        "exact_fields_match": exact_fields_match,
        "exact_drift_accepted": drift_is_diagnostic and not exact_fields_match,
        "reference_rows": len(reference["rows"]),
        "candidate_rows": len(candidate["rows"]),
        "columns_match": columns_match,
        "keys_match": keys_match,
        "missing_keys": [
            list(key) for key in sorted(reference_keys - candidate_keys)[:20]
        ],
        "extra_keys": [
            list(key) for key in sorted(candidate_keys - reference_keys)[:20]
        ],
        "exact_fields": list(TABLE_SPECS[name]["exact"]),
        "exact_field_comparison": exact,
        "numeric_delta": all_numeric_delta,
        "score_delta": score_numeric_delta,
    }
    return result


def grouped_transition_signature(
    artifact: dict[str, Any],
    group_field: str,
    x_field: str,
    state_fields: tuple[str, ...],
) -> dict[str, list[dict[str, str]]]:
    grouped: dict[str, list[dict[str, str]]] = {}
    for row in artifact["rows"]:
        grouped.setdefault(row[group_field], []).append(row)

    signatures: dict[str, list[dict[str, str]]] = {}
    for group, rows in sorted(grouped.items()):
        rows.sort(key=lambda row: float(row[x_field]))
        transitions: list[dict[str, str]] = []
        previous: tuple[str, ...] | None = None
        for row in rows:
            state = tuple(row[field] for field in state_fields)
            if state != previous:
                transition = {x_field: row[x_field]}
                transition.update({field: row[field] for field in state_fields})
                transitions.append(transition)
                previous = state
        signatures[group] = transitions
    return signatures


def first_trace_failures(artifact: dict[str, Any]) -> dict[str, object]:
    grouped: dict[str, list[dict[str, str]]] = {}
    for row in artifact["rows"]:
        grouped.setdefault(row["world"], []).append(row)

    failures: dict[str, object] = {}
    for world, rows in sorted(grouped.items()):
        rows.sort(key=lambda row: int(row["step"]))
        failed = next((row for row in rows if row["unlinkable"] == "0"), None)
        failures[world] = (
            {
                "step": failed["step"],
                "step_name": failed["step_name"],
            }
            if failed is not None
            else None
        )
    return failures


def compare_transitions(
    reference_tables: dict[str, dict[str, Any]],
    candidate_tables: dict[str, dict[str, Any]],
) -> dict[str, object]:
    reference_trace = grouped_transition_signature(
        reference_tables["trace"],
        "world",
        "step",
        ("a_eff", "unlinkable"),
    )
    candidate_trace = grouped_transition_signature(
        candidate_tables["trace"],
        "world",
        "step",
        ("a_eff", "unlinkable"),
    )
    reference_failures = first_trace_failures(reference_tables["trace"])
    candidate_failures = first_trace_failures(candidate_tables["trace"])

    reference_response = grouped_transition_signature(
        reference_tables["response_boundary"],
        "mode",
        "response_noise",
        ("a_eff", "unlinkable", "tau_priv"),
    )
    candidate_response = grouped_transition_signature(
        candidate_tables["response_boundary"],
        "mode",
        "response_noise",
        ("a_eff", "unlinkable", "tau_priv"),
    )
    reference_alpha = grouped_transition_signature(
        reference_tables["alpha_sensitivity"],
        "mode",
        "alpha",
        ("a_eff", "unlinkable", "tau_priv"),
    )
    candidate_alpha = grouped_transition_signature(
        candidate_tables["alpha_sensitivity"],
        "mode",
        "alpha",
        ("a_eff", "unlinkable", "tau_priv"),
    )

    result = {
        "trace_metric_transitions": {
            "match": reference_trace == candidate_trace,
            "reference": reference_trace,
            "candidate": candidate_trace,
        },
        "trace_first_failures": {
            "match": reference_failures == candidate_failures,
            "reference": reference_failures,
            "candidate": candidate_failures,
        },
        "response_boundary_transitions": {
            "match": reference_response == candidate_response,
            "reference": reference_response,
            "candidate": candidate_response,
        },
        "alpha_sensitivity_transitions": {
            "match": reference_alpha == candidate_alpha,
            "reference": reference_alpha,
            "candidate": candidate_alpha,
        },
    }
    result["required_pass"] = bool(
        result["trace_metric_transitions"]["match"]
    ) and bool(result["trace_first_failures"]["match"])
    result["all_match"] = all(
        bool(value["match"])
        for key, value in result.items()
        if key not in {"required_pass", "all_match"} and isinstance(value, dict)
    )
    return result


def comparison_factor(
    reference: Config, candidate: Config
) -> tuple[str, dict[str, int]]:
    if reference[1] == candidate[1]:
        return "membership_levels", {"sigma_decimals": reference[1]}
    if reference[0] == candidate[0]:
        return "sigma_decimals", {"membership_levels": reference[0]}
    return "combined", {}


def compare_configs(
    reference: Config,
    candidate: Config,
    artifacts: dict[Config, dict[str, dict[str, Any]]],
) -> dict[str, object]:
    factor, fixed = comparison_factor(reference, candidate)
    table_results = {
        name: compare_table(
            name,
            artifacts[reference][name],
            artifacts[candidate][name],
        )
        for name in TABLE_SPECS
    }
    transitions = compare_transitions(artifacts[reference], artifacts[candidate])
    maximum_core_score_delta = max(
        float(table_results[name]["score_delta"]["max_abs_delta"])
        for name in CORE_INVARIANT_TABLES
    )
    grid_efficacy_required = factor == "membership_levels"
    grid_efficacy_pass = (
        maximum_core_score_delta > 0.0 if grid_efficacy_required else True
    )
    core_invariants_pass = all(
        bool(table_results[name]["pass"]) for name in CORE_INVARIANT_TABLES
    )
    sensitivity_structure_pass = all(
        bool(table_results[name]["structure_pass"]) for name in SENSITIVITY_TABLES
    )
    passed = (
        core_invariants_pass
        and sensitivity_structure_pass
        and bool(transitions["required_pass"])
        and grid_efficacy_pass
    )

    return {
        "reference": suffix_for(reference),
        "candidate": suffix_for(candidate),
        "factor": factor,
        "fixed": fixed,
        "pass": passed,
        "core_invariants_pass": core_invariants_pass,
        "sensitivity_structure_pass": sensitivity_structure_pass,
        "sensitivity_drift_detected": not bool(transitions["all_match"]),
        "grid_efficacy": {
            "required": grid_efficacy_required,
            "pass": grid_efficacy_pass,
            "max_core_score_delta": maximum_core_score_delta,
            "detail": (
                "fixed-sigma membership-level edges must change at least one "
                "core privacy score"
                if grid_efficacy_required
                else "not required for this edge"
            ),
        },
        # Retain the original report's summary fields for downstream compatibility.
        "summary_verdicts_match": bool(
            table_results["summary"]["exact_fields_match"]
        ),
        "ablation_verdicts_match": bool(
            table_results["ablation_summary"]["exact_fields_match"]
        ),
        "budgets_match": bool(table_results["budget"]["exact_fields_match"])
        and bool(table_results["ablation_budget"]["exact_fields_match"]),
        "tables": table_results,
        "transitions": transitions,
    }


def write_matrix_report(report: dict[str, object]) -> Path:
    VERIFY_RESULTS.mkdir(parents=True, exist_ok=True)
    report_path = VERIFY_RESULTS / "reduced_5gaka_matrix_report.json"
    report_path.write_text(
        json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    return report_path


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Run and compare the reduced 5G-AKA verifier over an isolated "
            "membership-grid/sigma-precision matrix."
        )
    )
    parser.add_argument(
        "--levels",
        help=(
            "comma-separated membership-grid levels; forms a Cartesian product "
            f"with --sigma-decimals (default: {DEFAULT_LEVELS})"
        ),
    )
    parser.add_argument(
        "--sigma-decimals",
        help=(
            "comma-separated sigma fixed-point precisions; forms a Cartesian "
            f"product with --levels (default: {DEFAULT_SIGMA_DECIMALS})"
        ),
    )
    parser.add_argument(
        "--pairs",
        help=(
            "legacy explicit comma-separated levels:sigma_decimals pairs; "
            "cannot be combined with the Cartesian factor arguments"
        ),
    )
    parser.add_argument(
        "--skip-run",
        action="store_true",
        help="compare existing artifacts without rebuilding or rerunning verifiers",
    )
    args = parser.parse_args()
    configs, selection = select_configs(parser, args)

    if not args.skip_run:
        for config in configs:
            run_config(config)

    artifact_records: list[dict[str, object]] = []
    loaded_artifacts: dict[Config, dict[str, dict[str, Any]]] = {}
    for config in configs:
        record, loaded = validate_config_artifacts(config)
        artifact_records.append(record)
        loaded_artifacts[config] = loaded

    config_pairs = list(itertools.combinations(configs, 2))
    fixed_factor_edges = [
        pair
        for pair in config_pairs
        if comparison_factor(pair[0], pair[1])[0] != "combined"
    ]

    report: dict[str, object] = {
        "selection": selection,
        "configs": [[levels, decimals] for levels, decimals in configs],
        "fixed_factor_edges": [
            {
                "reference": suffix_for(reference),
                "candidate": suffix_for(candidate),
                "factor": comparison_factor(reference, candidate)[0],
                "fixed": comparison_factor(reference, candidate)[1],
            }
            for reference, candidate in fixed_factor_edges
        ],
        "artifacts": artifact_records,
        "comparisons": [],
        "status": "fail",
    }

    artifact_failures = [
        record for record in artifact_records if record["status"] != "pass"
    ]
    if artifact_failures:
        report_path = write_matrix_report(report)
        details = []
        for record in artifact_failures:
            for error in record["errors"]:
                details.append(f"{record['suffix']}: {error}")
        raise SystemExit(
            "per-config matrix artifacts are incomplete or invalid:\n- "
            + "\n- ".join(details)
            + f"\nsee {report_path}"
        )

    comparisons = [
        compare_configs(reference, candidate, loaded_artifacts)
        for reference, candidate in config_pairs
    ]
    report["comparisons"] = comparisons
    report["status"] = (
        "pass" if all(bool(comparison["pass"]) for comparison in comparisons) else "fail"
    )
    report_path = write_matrix_report(report)
    print(f"matrix_report={report_path}")
    print(f"configs={len(configs)}")
    print(f"fixed_factor_edges={len(fixed_factor_edges)}")
    print(
        "comparisons_failed="
        f"{sum(1 for comparison in comparisons if not comparison['pass'])}"
    )
    if report["status"] != "pass":
        raise SystemExit(f"matrix comparison failed; see {report_path}")


if __name__ == "__main__":
    main()
