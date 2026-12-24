#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import json
import math
import subprocess
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
VERIFY_DIR = ROOT / "verify"
VERIFY_RESULTS = VERIFY_DIR / "results"
VERIFY_EXPECTED = VERIFY_DIR / "expected"
TABLES = ROOT / "results" / "tables"

DEFAULT_ALPHA = 0.50
DEFAULT_LEVELS = 101
DEFAULT_SIGMA_DECIMALS = 2
DEFAULT_RESPONSE_MIN = 20
DEFAULT_RESPONSE_MAX = 40
DEFAULT_RESPONSE_STEP = 1
DEFAULT_ALPHA_VALUES = "0.35,0.40,0.45,0.50,0.55,0.60,0.65,0.70"
DEFAULT_MAX_BUDGET_SESSIONS = 6


class Verifier:
    def __init__(self) -> None:
        self.checks: list[dict[str, Any]] = []

    def check(self, name: str, condition: bool, detail: str, **values: Any) -> None:
        self.checks.append(
            {
                "name": name,
                "passed": bool(condition),
                "detail": detail,
                "values": values,
            }
        )

    @property
    def ok(self) -> bool:
        return all(check["passed"] for check in self.checks)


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


def f(row: dict[str, str], key: str) -> float:
    return float(row[key])


def i(row: dict[str, str], key: str) -> int:
    return int(row[key])


def approx(a: float, b: float, tol: float = 1e-6) -> bool:
    if math.isinf(a) or math.isinf(b):
        return a == b
    return abs(a - b) <= tol


def log2_or_neg_inf(support: int) -> float:
    return math.log2(support) if support > 0 else float("-inf")


def normalized_anonymity(support: int, domain_size: int = 2) -> float:
    if support <= 0 or domain_size <= 1:
        return 0.0
    return log2_or_neg_inf(support) / math.log2(domain_size)


def mu_alt(row: dict[str, str]) -> float:
    return min(f(row, "mu_ue_a"), f(row, "mu_ue_b"))


def sort_key_alpha(row: dict[str, str]) -> float:
    return float(row["alpha"])


def sort_key_response_noise(row: dict[str, str]) -> float:
    return float(row["response_noise"])


def expected_support(row: dict[str, str], alpha: float, *, prefix: str = "") -> int:
    fields = [prefix + "mu_ue_a", prefix + "mu_ue_b"]
    return sum(1 for field in fields if float(row[field]) >= alpha)


def verify_metric_row(
    verifier: Verifier,
    row: dict[str, str],
    alpha: float,
    *,
    context: str,
    mu_prefix: str = "",
    eff_key: str = "a_eff",
    h_key: str = "h_priv",
    a_norm_key: str = "a_norm",
    unlinkable_key: str = "unlinkable",
) -> None:
    support = expected_support(row, alpha, prefix=mu_prefix)
    verifier.check(
        f"{context}: a_eff",
        support == i(row, eff_key),
        "reported support size matches alpha-cut support",
        expected=support,
        actual=i(row, eff_key),
    )
    verifier.check(
        f"{context}: h_priv",
        approx(log2_or_neg_inf(support), f(row, h_key)),
        "reported Hartley value matches support size",
        expected=log2_or_neg_inf(support),
        actual=f(row, h_key),
    )
    verifier.check(
        f"{context}: a_norm",
        approx(normalized_anonymity(support), f(row, a_norm_key)),
        "reported normalized anonymity matches support size",
        expected=normalized_anonymity(support),
        actual=f(row, a_norm_key),
    )
    verifier.check(
        f"{context}: unlinkable",
        int(support >= 2) == i(row, unlinkable_key),
        "unlinkability bit matches support threshold",
        expected=int(support >= 2),
        actual=i(row, unlinkable_key),
    )


def grouped(rows: list[dict[str, str]], *keys: str) -> dict[tuple[str, ...], dict[str, str]]:
    return {tuple(row[key] for key in keys): row for row in rows}


def verify_trace(verifier: Verifier, trace_rows: list[dict[str, str]], alpha: float) -> None:
    expected_steps = [
        "s1_public_concealed_id",
        "s1_leak_concealed_id",
        "s1_public_challenge",
        "s1_leak_response",
        "s1_public_response",
        "s2_public_concealed_id",
        "s2_leak_concealed_id",
        "s2_public_challenge",
        "s2_leak_response",
        "s2_public_response",
    ]
    by_world: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in trace_rows:
        by_world[row["world"]].append(row)

    verifier.check(
        "trace: worlds present",
        set(by_world) == {"same_user", "different_user"},
        "trace contains both worlds",
        worlds=sorted(by_world),
    )

    for world, rows in by_world.items():
        rows.sort(key=lambda row: i(row, "step"))
        verifier.check(
            f"trace:{world}: length",
            len(rows) == 10,
            "each world has the fixed 10-step reduced trace",
            actual=len(rows),
        )
        verifier.check(
            f"trace:{world}: step numbers",
            [i(row, "step") for row in rows] == list(range(1, 11)),
            "step numbers are contiguous from 1 to 10",
            actual=[i(row, "step") for row in rows],
        )
        verifier.check(
            f"trace:{world}: step names",
            [row["step_name"] for row in rows] == expected_steps,
            "step names match the reduced two-session schedule",
            actual=[row["step_name"] for row in rows],
        )
        for row in rows:
            verify_metric_row(
                verifier,
                row,
                alpha,
                context=f"trace:{world}:step{row['step']}",
            )

        first_fail = next((row for row in rows if i(row, "unlinkable") == 0), None)
        verifier.check(
            f"trace:{world}: first failure exists",
            first_fail is not None,
            "a first threshold-crossing step is present",
            step=first_fail["step_name"] if first_fail else None,
        )
        if first_fail is not None:
            verifier.check(
                f"trace:{world}: first failure location",
                first_fail["step_name"] == "s2_leak_response",
                "first failure occurs at target response leakage",
                actual=first_fail["step_name"],
            )

        concealed_row = rows[6]
        response_row = rows[8]
        verifier.check(
            f"trace:{world}: concealed remains above alpha",
            mu_alt(concealed_row) > alpha and i(concealed_row, "unlinkable") == 1,
            "concealed-only target leakage does not cross the default threshold",
            mu_alt=mu_alt(concealed_row),
        )
        verifier.check(
            f"trace:{world}: response crosses alpha",
            mu_alt(response_row) < alpha and i(response_row, "unlinkable") == 0,
            "response leakage is the first default one-session witness",
            mu_alt=mu_alt(response_row),
        )


def verify_trace_transitions(verifier: Verifier, trace_rows: list[dict[str, str]]) -> None:
    tracked_fields = [
        "anchor_concealed_mean",
        "anchor_concealed_sigma",
        "anchor_response_mean",
        "anchor_response_sigma",
        "target_concealed_mean",
        "target_concealed_sigma",
        "target_response_mean",
        "target_response_sigma",
        "mu_ue_a",
        "mu_ue_b",
        "a_eff",
        "h_priv",
        "a_norm",
        "unlinkable",
    ]
    by_world: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in trace_rows:
        by_world[row["world"]].append(row)

    for world, rows in by_world.items():
        world_specific = {
            "s1_public_concealed_id": set(),
            "s1_leak_concealed_id": {"anchor_concealed_mean", "anchor_concealed_sigma"},
            "s1_public_challenge": set(),
            "s1_leak_response": {"anchor_response_mean", "anchor_response_sigma"},
            "s1_public_response": set(),
            "s2_public_concealed_id": set(),
            "s2_leak_concealed_id": {
                "target_concealed_mean",
                "target_concealed_sigma",
                "mu_ue_b" if world == "same_user" else "mu_ue_a",
            },
            "s2_public_challenge": set(),
            "s2_leak_response": {
                "target_response_mean",
                "target_response_sigma",
                "mu_ue_b" if world == "same_user" else "mu_ue_a",
                "a_eff",
                "h_priv",
                "a_norm",
                "unlinkable",
            },
            "s2_public_response": set(),
        }
        rows.sort(key=lambda row: i(row, "step"))
        previous = rows[0]
        verifier.check(
            f"transitions:{world}: initial target symmetry",
            approx(f(previous, "mu_ue_a"), 1.0) and approx(f(previous, "mu_ue_b"), 1.0),
            "trace starts from the fully ambiguous target-session prior",
        )
        for row in rows[1:]:
            changed = {
                field
                for field in tracked_fields
                if not approx(float(previous[field]), float(row[field]))
            }
            expected = world_specific[row["step_name"]]
            verifier.check(
                f"transitions:{world}:{row['step_name']}",
                changed == expected,
                "only the intended state components change at this step",
                changed=sorted(changed),
                expected=sorted(expected),
            )
            previous = row


def verify_summary(verifier: Verifier, rows: list[dict[str, str]], alpha: float) -> None:
    keyed = grouped(rows, "world", "mode")
    expected_keys = {
        ("same_user", "public_only"),
        ("same_user", "leaky"),
        ("different_user", "public_only"),
        ("different_user", "leaky"),
    }
    verifier.check(
        "summary: expected rows",
        set(keyed) == expected_keys,
        "summary contains public-only and leaky rows for both worlds",
        rows=sorted(set(keyed)),
    )

    for key, row in keyed.items():
        verify_metric_row(verifier, row, alpha, context=f"summary:{key[0]}:{key[1]}")

    same_public = keyed[("same_user", "public_only")]
    diff_public = keyed[("different_user", "public_only")]
    verifier.check(
        "summary: public-only fully ambiguous",
        all(
            approx(f(row, "mu_ue_a"), 1.0) and approx(f(row, "mu_ue_b"), 1.0)
            and i(row, "unlinkable") == 1
            for row in [same_public, diff_public]
        ),
        "public-only mode keeps both candidates fully plausible in both worlds",
    )

    same_leaky = keyed[("same_user", "leaky")]
    diff_leaky = keyed[("different_user", "leaky")]
    verifier.check(
        "summary: leaky mirror symmetry",
        approx(f(same_leaky, "mu_ue_a"), f(diff_leaky, "mu_ue_b"))
        and approx(f(same_leaky, "mu_ue_b"), f(diff_leaky, "mu_ue_a")),
        "same-user and different-user leaky summaries are mirror images",
        same=(f(same_leaky, "mu_ue_a"), f(same_leaky, "mu_ue_b")),
        diff=(f(diff_leaky, "mu_ue_a"), f(diff_leaky, "mu_ue_b")),
    )
    verifier.check(
        "summary: leaky threshold crossed",
        mu_alt(same_leaky) < alpha and mu_alt(diff_leaky) < alpha,
        "default leaky mode crosses the threshold in both worlds",
        same_mu_alt=mu_alt(same_leaky),
        diff_mu_alt=mu_alt(diff_leaky),
    )


def verify_ablation(
    verifier: Verifier,
    summary_rows: list[dict[str, str]],
    budget_rows: list[dict[str, str]],
    alpha: float,
) -> None:
    summary_keyed = grouped(summary_rows, "world", "mode")
    budget_keyed = grouped(budget_rows, "world", "mode")
    modes = ["public_only", "concealed_only", "response_only", "both"]

    for world in ["same_user", "different_user"]:
        for mode in modes:
            verify_metric_row(
                verifier,
                summary_keyed[(world, mode)],
                alpha,
                context=f"ablation_summary:{world}:{mode}",
            )
            verify_metric_row(
                verifier,
                budget_keyed[(world, mode)],
                alpha,
                context=f"ablation_budget:{world}:{mode}",
                eff_key="a_eff_final",
                h_key="h_priv_final",
                a_norm_key="a_norm_final",
                unlinkable_key="unlinkable_final",
            )

    for mode in modes:
        same = summary_keyed[("same_user", mode)]
        diff = summary_keyed[("different_user", mode)]
        verifier.check(
            f"ablation_summary:{mode}: mirror symmetry",
            approx(f(same, "mu_ue_a"), f(diff, "mu_ue_b"))
            and approx(f(same, "mu_ue_b"), f(diff, "mu_ue_a"))
            and i(same, "unlinkable") == i(diff, "unlinkable"),
            "ablation summaries are world-symmetric",
        )

    same_public = summary_keyed[("same_user", "public_only")]
    same_concealed = summary_keyed[("same_user", "concealed_only")]
    same_response = summary_keyed[("same_user", "response_only")]
    same_both = summary_keyed[("same_user", "both")]
    verifier.check(
        "ablation_summary: severity ordering",
        mu_alt(same_public) > mu_alt(same_concealed) > mu_alt(same_response) > mu_alt(same_both),
        "default calibration orders site severity as public > concealed > response > both",
        values={
            "public_only": mu_alt(same_public),
            "concealed_only": mu_alt(same_concealed),
            "response_only": mu_alt(same_response),
            "both": mu_alt(same_both),
        },
    )

    expected_status = {
        "public_only": 1,
        "concealed_only": 1,
        "response_only": 0,
        "both": 0,
    }
    expected_tau = {
        "public_only": -1,
        "concealed_only": 3,
        "response_only": 1,
        "both": 1,
    }
    for mode, unlinkable in expected_status.items():
        row = same_concealed if mode == "concealed_only" else summary_keyed[("same_user", mode)]
        verifier.check(
            f"ablation_summary:{mode}: expected verdict",
            i(row, "unlinkable") == unlinkable,
            "default ablation verdict matches the intended reduced-model behaviour",
            actual=i(row, "unlinkable"),
            expected=unlinkable,
        )
    for mode, tau_priv in expected_tau.items():
        row = budget_keyed[("same_user", mode)]
        verifier.check(
            f"ablation_budget:{mode}: expected tau_priv",
            i(row, "tau_priv") == tau_priv,
            "default ablation budget matches the intended reduced-model behaviour",
            actual=i(row, "tau_priv"),
            expected=tau_priv,
        )


def verify_trace_vs_summary(
    verifier: Verifier,
    trace_rows: list[dict[str, str]],
    summary_rows: list[dict[str, str]],
    ablation_rows: list[dict[str, str]],
) -> None:
    trace_by_world: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in trace_rows:
        trace_by_world[row["world"]].append(row)
    summary_keyed = grouped(summary_rows, "world", "mode")
    ablation_keyed = grouped(ablation_rows, "world", "mode")

    for world in ["same_user", "different_user"]:
        final_trace = sorted(trace_by_world[world], key=lambda row: i(row, "step"))[-1]
        leaky_summary = summary_keyed[(world, "leaky")]
        both_ablation = ablation_keyed[(world, "both")]
        verifier.check(
            f"cross:{world}: trace matches leaky summary",
            approx(f(final_trace, "mu_ue_a"), f(leaky_summary, "mu_ue_a"))
            and approx(f(final_trace, "mu_ue_b"), f(leaky_summary, "mu_ue_b"))
            and i(final_trace, "unlinkable") == i(leaky_summary, "unlinkable"),
            "final trace row matches the leaky summary row",
        )
        verifier.check(
            f"cross:{world}: leaky equals both ablation",
            approx(f(leaky_summary, "mu_ue_a"), f(both_ablation, "mu_ue_a"))
            and approx(f(leaky_summary, "mu_ue_b"), f(both_ablation, "mu_ue_b"))
            and i(leaky_summary, "unlinkable") == i(both_ablation, "unlinkable"),
            "leaky summary agrees with the both-sites ablation row",
        )


def verify_murphi(
    verifier: Verifier,
    murphi_rows: list[dict[str, str]],
    ablation_rows: list[dict[str, str]],
) -> None:
    keyed = {row["model"]: row for row in murphi_rows}
    expected = {
        "paired_safe": ("public_only", "pass", "", 9, 8),
        "paired_concealed_only": ("concealed_only", "pass", "", 9, 8),
        "paired_response_only": (
            "response_only",
            "fail",
            "same-user world preserves unlinkability",
            8,
            7,
        ),
        "paired_leaky": ("both", "fail", "same-user world preserves unlinkability", 8, 7),
    }

    summary_keyed = grouped(ablation_rows, "world", "mode")

    verifier.check(
        "murphi: expected models",
        set(keyed) == set(expected),
        "paired Murphi summary contains all four reduced modes",
        models=sorted(keyed),
    )

    for model, (mode, status, invariant, states, rules) in expected.items():
        row = keyed[model]
        verifier.check(
            f"murphi:{model}: status",
            row["status"] == status,
            "Murphi status matches the expected reduced verdict",
            actual=row["status"],
            expected=status,
        )
        verifier.check(
            f"murphi:{model}: invariant",
            row["invariant"] == invariant,
            "Murphi invariant field matches the expected reduced verdict",
            actual=row["invariant"],
            expected=invariant,
        )
        verifier.check(
            f"murphi:{model}: state/rule counts",
            i(row, "states") == states and i(row, "rules") == rules,
            "Murphi exploration size matches the fixed reduced schedule",
            actual=(i(row, "states"), i(row, "rules")),
            expected=(states, rules),
        )
        verifier.check(
            f"murphi:{model}: runtime/statebits",
            f(row, "runtime_s") > 0.0 and i(row, "state_bits") > 0,
            "Murphi runtime and encoded state size are positive",
            runtime_s=f(row, "runtime_s"),
            state_bits=i(row, "state_bits"),
        )

        standalone_same = summary_keyed[("same_user", mode)]
        expected_fail = 0 if row["status"] == "pass" else 1
        verifier.check(
            f"murphi:{model}: standalone agreement",
            int(i(standalone_same, "unlinkable") == 0) == expected_fail,
            "Murphi pass/fail agrees with the same-user standalone ablation verdict",
            standalone_unlinkable=i(standalone_same, "unlinkable"),
            murphi_status=row["status"],
        )


def verify_alpha_sensitivity(
    verifier: Verifier,
    rows: list[dict[str, str]],
) -> None:
    by_mode: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in rows:
        by_mode[row["mode"]].append(row)

    for mode, mode_rows in by_mode.items():
        mode_rows.sort(key=sort_key_alpha)
        mu_values = [f(row, "mu_alt") for row in mode_rows]
        verifier.check(
            f"alpha_sensitivity:{mode}: mu_alt stable",
            all(approx(mu_values[0], value) for value in mu_values[1:]),
            "one-session alternate score is independent of alpha",
            mu_values=mu_values,
        )

        tau_values = [i(row, "tau_priv") if i(row, "tau_priv") >= 0 else 10**9 for row in mode_rows]
        verifier.check(
            f"alpha_sensitivity:{mode}: tau monotone",
            all(a >= b for a, b in zip(tau_values, tau_values[1:])),
            "privacy budget is non-increasing as alpha becomes stricter",
            tau_values=tau_values,
        )

        for row in mode_rows:
            expected_unlinkable = int(f(row, "mu_alt") >= f(row, "alpha"))
            verifier.check(
                f"alpha_sensitivity:{mode}:{row['alpha']}: verdict",
                i(row, "unlinkable") == expected_unlinkable,
                "one-session unlinkability agrees with the alpha-cut on the alternate score",
                mu_alt=f(row, "mu_alt"),
                alpha=f(row, "alpha"),
                actual=i(row, "unlinkable"),
                expected=expected_unlinkable,
            )

    public_rows = sorted(by_mode["public_only"], key=sort_key_alpha)
    verifier.check(
        "alpha_sensitivity: public_only always safe",
        all(i(row, "unlinkable") == 1 and i(row, "tau_priv") == -1 for row in public_rows),
        "public-only mode remains unlinkable for the whole alpha sweep",
    )


def verify_response_boundary(
    verifier: Verifier,
    rows: list[dict[str, str]],
) -> None:
    by_mode: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in rows:
        by_mode[row["mode"]].append(row)

    for mode, mode_rows in by_mode.items():
        mode_rows.sort(key=sort_key_response_noise)
        mu_values = [f(row, "mu_alt") for row in mode_rows]
        tau_values = [i(row, "tau_priv") if i(row, "tau_priv") >= 0 else 10**9 for row in mode_rows]
        verifier.check(
            f"response_boundary:{mode}: mu_alt monotone",
            all(a <= b for a, b in zip(mu_values, mu_values[1:])),
            "weaker response leakage raises the alternate-candidate score monotonically",
            mu_values=mu_values,
        )
        verifier.check(
            f"response_boundary:{mode}: tau monotone",
            all(a <= b for a, b in zip(tau_values, tau_values[1:])),
            "weaker response leakage never decreases the privacy budget",
            tau_values=tau_values,
        )
        for row in mode_rows:
            expected_unlinkable = int(f(row, "mu_alt") >= f(row, "alpha"))
            verifier.check(
                f"response_boundary:{mode}:{row['response_noise']}: verdict",
                i(row, "unlinkable") == expected_unlinkable,
                "one-session unlinkability agrees with the alpha-cut on the alternate score",
                mu_alt=f(row, "mu_alt"),
                alpha=f(row, "alpha"),
                actual=i(row, "unlinkable"),
                expected=expected_unlinkable,
            )


def verify_default_snapshot(
    verifier: Verifier,
    summary_rows: list[dict[str, str]],
    ablation_summary_rows: list[dict[str, str]],
    ablation_budget_rows: list[dict[str, str]],
    murphi_rows: list[dict[str, str]],
    trace_rows: list[dict[str, str]],
    levels: int,
    sigma_decimals: int,
) -> None:
    snapshot_path = VERIFY_EXPECTED / f"reduced_5gaka_snapshot_lvl{levels}_d{sigma_decimals}.json"
    snapshot = json.loads(snapshot_path.read_text(encoding="utf-8"))

    summary_keyed = grouped(summary_rows, "world", "mode")
    ablation_summary_keyed = grouped(ablation_summary_rows, "world", "mode")
    ablation_budget_keyed = grouped(ablation_budget_rows, "world", "mode")
    murphi_keyed = {row["model"]: row for row in murphi_rows}
    trace_keyed = grouped(trace_rows, "world", "step_name")

    for key, expected in snapshot["summary"].items():
        world, mode = key.split("|")
        row = summary_keyed[(world, mode)]
        verifier.check(
            f"snapshot:summary:{key}",
            approx(f(row, "mu_ue_a"), expected["mu_ue_a"])
            and approx(f(row, "mu_ue_b"), expected["mu_ue_b"])
            and i(row, "a_eff") == expected["a_eff"]
            and i(row, "unlinkable") == expected["unlinkable"],
            "default summary row matches the frozen regression snapshot",
            actual={
                "mu_ue_a": f(row, "mu_ue_a"),
                "mu_ue_b": f(row, "mu_ue_b"),
                "a_eff": i(row, "a_eff"),
                "unlinkable": i(row, "unlinkable"),
            },
            expected=expected,
        )

    for key, expected in snapshot["ablation_summary"].items():
        world, mode = key.split("|")
        row = ablation_summary_keyed[(world, mode)]
        verifier.check(
            f"snapshot:ablation_summary:{key}",
            approx(f(row, "mu_ue_a"), expected["mu_ue_a"])
            and approx(f(row, "mu_ue_b"), expected["mu_ue_b"])
            and i(row, "a_eff") == expected["a_eff"]
            and i(row, "unlinkable") == expected["unlinkable"],
            "default ablation-summary row matches the frozen regression snapshot",
            actual={
                "mu_ue_a": f(row, "mu_ue_a"),
                "mu_ue_b": f(row, "mu_ue_b"),
                "a_eff": i(row, "a_eff"),
                "unlinkable": i(row, "unlinkable"),
            },
            expected=expected,
        )

    for key, expected in snapshot["ablation_budget"].items():
        world, mode = key.split("|")
        row = ablation_budget_keyed[(world, mode)]
        verifier.check(
            f"snapshot:ablation_budget:{key}",
            i(row, "tau_priv") == expected["tau_priv"]
            and i(row, "final_session") == expected["final_session"]
            and i(row, "unlinkable_final") == expected["unlinkable_final"],
            "default ablation-budget row matches the frozen regression snapshot",
            actual={
                "tau_priv": i(row, "tau_priv"),
                "final_session": i(row, "final_session"),
                "unlinkable_final": i(row, "unlinkable_final"),
            },
            expected=expected,
        )

    for model, expected in snapshot["murphi"].items():
        row = murphi_keyed[model]
        verifier.check(
            f"snapshot:murphi:{model}",
            row["status"] == expected["status"]
            and row["invariant"] == expected["invariant"]
            and i(row, "states") == expected["states"]
            and i(row, "rules") == expected["rules"],
            "default paired Murphi summary matches the frozen regression snapshot",
            actual={
                "status": row["status"],
                "invariant": row["invariant"],
                "states": i(row, "states"),
                "rules": i(row, "rules"),
            },
            expected=expected,
        )

    for key, expected in snapshot["trace"].items():
        world, step_name = key.split("|")
        row = trace_keyed[(world, step_name)]
        verifier.check(
            f"snapshot:trace:{key}",
            approx(f(row, "mu_ue_a"), expected["mu_ue_a"])
            and approx(f(row, "mu_ue_b"), expected["mu_ue_b"])
            and i(row, "unlinkable") == expected["unlinkable"],
            "default trace witness row matches the frozen regression snapshot",
            actual={
                "mu_ue_a": f(row, "mu_ue_a"),
                "mu_ue_b": f(row, "mu_ue_b"),
                "unlinkable": i(row, "unlinkable"),
            },
            expected=expected,
        )


def write_report(verifier: Verifier, files: dict[str, str], args: argparse.Namespace) -> Path:
    VERIFY_RESULTS.mkdir(parents=True, exist_ok=True)
    suffix = f"lvl{args.levels}_d{args.sigma_decimals}"
    path = VERIFY_RESULTS / f"reduced_5gaka_verification_report_{suffix}.json"
    report = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "status": "pass" if verifier.ok else "fail",
        "args": vars(args),
        "pair_murphi_configuration": {
            "levels": DEFAULT_LEVELS,
            "sigma_decimals": DEFAULT_SIGMA_DECIMALS,
            "scope": "fixed qualitative endpoint cross-check",
        },
        "files": files,
        "checks": verifier.checks,
        "summary": {
            "total": len(verifier.checks),
            "passed": sum(1 for check in verifier.checks if check["passed"]),
            "failed": sum(1 for check in verifier.checks if not check["passed"]),
        },
    }
    path.write_text(json.dumps(report, indent=2, sort_keys=True), encoding="utf-8")
    return path


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Independent consistency checks for the reduced 5G-AKA model and implementation."
    )
    parser.add_argument("--levels", type=int, default=DEFAULT_LEVELS)
    parser.add_argument("--sigma-decimals", type=int, default=DEFAULT_SIGMA_DECIMALS)
    parser.add_argument("--alpha-values", default=DEFAULT_ALPHA_VALUES)
    parser.add_argument("--response-min", type=int, default=DEFAULT_RESPONSE_MIN)
    parser.add_argument("--response-max", type=int, default=DEFAULT_RESPONSE_MAX)
    parser.add_argument("--response-step", type=int, default=DEFAULT_RESPONSE_STEP)
    parser.add_argument("--skip-run", action="store_true")
    parser.add_argument("--skip-sensitivity", action="store_true")
    parser.add_argument("--skip-snapshot", action="store_true")
    args = parser.parse_args()

    suffix = f"lvl{args.levels}_d{args.sigma_decimals}"

    if not args.skip_run:
        run_cmd(
            [
                sys.executable,
                "scripts/run_reduced_5gaka_experiments.py",
                "--levels",
                str(args.levels),
                "--sigma-decimals",
                str(args.sigma_decimals),
            ],
            ROOT,
        )
        run_cmd([sys.executable, "scripts/run_reduced_5gaka_pair_murphi.py"], ROOT)
        if not args.skip_sensitivity:
            run_cmd(
                [
                    sys.executable,
                    "scripts/run_reduced_5gaka_sensitivity.py",
                    "--levels",
                    str(args.levels),
                    "--sigma-decimals",
                    str(args.sigma_decimals),
                    "--response-min",
                    str(args.response_min),
                    "--response-max",
                    str(args.response_max),
                    "--response-step",
                    str(args.response_step),
                    "--alpha-values",
                    args.alpha_values,
                ],
                ROOT,
            )

    files = {
        "trace": str(TABLES / f"reduced_5gaka_trace_{suffix}.csv"),
        "summary": str(TABLES / f"reduced_5gaka_summary_{suffix}.csv"),
        "ablation_summary": str(TABLES / f"reduced_5gaka_ablation_summary_{suffix}.csv"),
        "ablation_budget": str(TABLES / f"reduced_5gaka_ablation_budget_{suffix}.csv"),
        "pair_murphi_summary": str(TABLES / "reduced_5gaka_pair_murphi_summary.csv"),
        "alpha_sensitivity": str(TABLES / f"reduced_5gaka_alpha_sensitivity_{suffix}.csv"),
        "response_boundary": str(TABLES / f"reduced_5gaka_response_boundary_{suffix}.csv"),
    }

    trace_rows = read_csv(Path(files["trace"]))
    summary_rows = read_csv(Path(files["summary"]))
    ablation_summary_rows = read_csv(Path(files["ablation_summary"]))
    ablation_budget_rows = read_csv(Path(files["ablation_budget"]))
    murphi_rows = read_csv(Path(files["pair_murphi_summary"]))

    verifier = Verifier()
    verify_trace(verifier, trace_rows, DEFAULT_ALPHA)
    verify_trace_transitions(verifier, trace_rows)
    verify_summary(verifier, summary_rows, DEFAULT_ALPHA)
    verify_ablation(verifier, ablation_summary_rows, ablation_budget_rows, DEFAULT_ALPHA)
    verify_trace_vs_summary(verifier, trace_rows, summary_rows, ablation_summary_rows)
    verify_murphi(verifier, murphi_rows, ablation_summary_rows)
    snapshot_path = VERIFY_EXPECTED / f"reduced_5gaka_snapshot_lvl{args.levels}_d{args.sigma_decimals}.json"
    if not args.skip_snapshot:
        if not snapshot_path.exists():
            raise SystemExit(
                f"required snapshot is missing: {snapshot_path}; "
                "use --skip-snapshot only while intentionally regenerating it"
            )
        verify_default_snapshot(
            verifier,
            summary_rows,
            ablation_summary_rows,
            ablation_budget_rows,
            murphi_rows,
            trace_rows,
            args.levels,
            args.sigma_decimals,
        )

    if not args.skip_sensitivity:
        alpha_rows = read_csv(Path(files["alpha_sensitivity"]))
        response_rows = read_csv(Path(files["response_boundary"]))
        verify_alpha_sensitivity(verifier, alpha_rows)
        verify_response_boundary(verifier, response_rows)

    report_path = write_report(verifier, files, args)
    print(f"verification_report={report_path}")
    print(f"checks_total={len(verifier.checks)}")
    print(f"checks_failed={sum(1 for check in verifier.checks if not check['passed'])}")
    if not verifier.ok:
        raise SystemExit("verification failed; see report")


if __name__ == "__main__":
    main()
