#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import os
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MPL_CONFIG = ROOT / "results" / ".matplotlib"
XDG_CACHE = ROOT / "results" / ".cache"
MPL_CONFIG.mkdir(parents=True, exist_ok=True)
XDG_CACHE.mkdir(parents=True, exist_ok=True)
os.environ.setdefault("MPLBACKEND", "Agg")
os.environ.setdefault("MPLCONFIGDIR", str(MPL_CONFIG))
os.environ.setdefault("XDG_CACHE_HOME", str(XDG_CACHE))

import matplotlib.pyplot as plt


FDY_ROOT = ROOT.parent / "FDY"
FUZZY_DIR = FDY_ROOT / "Murphi3.1" / "fuzzy"
CORE_DIR = ROOT / "core"
MODEL = ROOT / "models" / "reduced_5gaka_privacy_experiment.cpp"
CORE_MODEL = CORE_DIR / "reduced_privacy_metrics.cpp"
RESULTS = ROOT / "results"
TABLES = RESULTS / "tables"
FIGURES = RESULTS / "figures"
LOGS = RESULTS / "logs"
BIN = RESULTS / "bin"

DEFAULT_TRACE_CONCEALED = 90.0
DEFAULT_TRACE_RESPONSE = 25.0
DEFAULT_MAX_BUDGET_SESSIONS = 6


def run_cmd(cmd: list[str], cwd: Path, log_path: Path | None = None) -> str:
    proc = subprocess.run(cmd, cwd=str(cwd), text=True, capture_output=True)
    text = proc.stdout + proc.stderr
    if log_path is not None:
        log_path.write_text(text, encoding="utf-8")
    if proc.returncode != 0:
        raise SystemExit(
            f"command failed ({proc.returncode}): {' '.join(cmd)}"
            + (f"; see {log_path}" if log_path is not None else "")
        )
    return text


def build_binary(levels: int, sigma_decimals: int) -> Path:
    TABLES.mkdir(parents=True, exist_ok=True)
    FIGURES.mkdir(parents=True, exist_ok=True)
    LOGS.mkdir(parents=True, exist_ok=True)
    BIN.mkdir(parents=True, exist_ok=True)

    suffix = f"lvl{levels}_d{sigma_decimals}"
    binary = BIN / f"reduced_5gaka_privacy_experiment_{suffix}"
    compile_cmd = [
        "g++",
        "-std=c++17",
        "-O2",
        f"-DFDY_MEMBERSHIP_LEVELS={levels}",
        f"-DFDY_SIGMA_DECIMALS={sigma_decimals}",
        "-I",
        str(FUZZY_DIR),
        "-I",
        str(CORE_DIR),
        str(FUZZY_DIR / "fuzzy_number.cpp"),
        str(FUZZY_DIR / "fuzzy_ops.cpp"),
        str(CORE_MODEL),
        str(MODEL),
        "-o",
        str(binary),
    ]
    run_cmd(
        compile_cmd,
        ROOT,
        LOGS / f"build_reduced_5gaka_sensitivity_{suffix}.log",
    )
    return binary


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def mu_alt(row: dict[str, str]) -> float:
    return min(float(row["mu_ue_a"]), float(row["mu_ue_b"]))


def pick_representative(
    rows: list[dict[str, str]],
    mode: str,
    *,
    tau: bool = False,
) -> dict[str, str]:
    same = next(r for r in rows if r["mode"] == mode and r["world"] == "same_user")
    diff = next(
        r for r in rows if r["mode"] == mode and r["world"] == "different_user"
    )
    if abs(mu_alt(same) - mu_alt(diff)) > 1e-6:
        raise SystemExit(f"world asymmetry detected for mode {mode}")
    if same["unlinkable" if not tau else "unlinkable_final"] != diff[
        "unlinkable" if not tau else "unlinkable_final"
    ]:
        raise SystemExit(f"unlinkability asymmetry detected for mode {mode}")
    if tau and same["tau_priv"] != diff["tau_priv"]:
        raise SystemExit(f"tau_priv asymmetry detected for mode {mode}")
    return same


def run_model(binary: Path, extra_args: list[str]) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    with tempfile.TemporaryDirectory(dir=str(RESULTS)) as tmp_dir_name:
        tmp_dir = Path(tmp_dir_name)
        trace_csv = tmp_dir / "trace.csv"
        summary_csv = tmp_dir / "summary.csv"
        budget_csv = tmp_dir / "budget.csv"
        ablation_summary_csv = tmp_dir / "ablation_summary.csv"
        ablation_budget_csv = tmp_dir / "ablation_budget.csv"
        cmd = [
            str(binary),
            str(trace_csv),
            str(summary_csv),
            str(budget_csv),
            str(ablation_summary_csv),
            str(ablation_budget_csv),
            *extra_args,
        ]
        run_cmd(cmd, ROOT)
        return read_csv(ablation_summary_csv), read_csv(ablation_budget_csv)


def write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, object]]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def parse_alpha_values(spec: str) -> list[float]:
    return [float(token) for token in spec.split(",") if token.strip()]


def render_response_boundary(
    rows: list[dict[str, object]],
    figure_path: Path,
    alpha: float,
) -> None:
    figure_path.parent.mkdir(parents=True, exist_ok=True)
    mode_order = ["response_only", "both"]
    labels = {"response_only": "response-only", "both": "both sites"}
    colors = {"response_only": "#1f77b4", "both": "#d62728"}

    fig, axes = plt.subplots(2, 1, figsize=(7.0, 6.0), sharex=True)
    for mode in mode_order:
        mode_rows = [row for row in rows if row["mode"] == mode]
        x = [float(row["response_noise"]) for row in mode_rows]
        y_mu = [float(row["mu_alt"]) for row in mode_rows]
        y_tau = [
            DEFAULT_MAX_BUDGET_SESSIONS + 1
            if int(row["tau_priv"]) < 0
            else int(row["tau_priv"])
            for row in mode_rows
        ]
        axes[0].plot(x, y_mu, marker="o", label=labels[mode], color=colors[mode])
        axes[1].plot(x, y_tau, marker="o", label=labels[mode], color=colors[mode])

    axes[0].axhline(alpha, color="black", linestyle="--", linewidth=1.0, label=f"alpha={alpha:.2f}")
    axes[0].set_ylabel("Alt. score")
    axes[0].set_title("Response-Noise Boundary Sweep")
    axes[0].grid(alpha=0.25)
    axes[0].legend(frameon=False, ncol=3, fontsize=9)

    axes[1].set_xlabel("Response noise")
    axes[1].set_ylabel("tau_priv")
    axes[1].set_yticks(
        list(range(1, DEFAULT_MAX_BUDGET_SESSIONS + 2)),
        [str(v) for v in range(1, DEFAULT_MAX_BUDGET_SESSIONS + 1)] + [">6"],
    )
    axes[1].grid(alpha=0.25)

    fig.tight_layout()
    fig.savefig(figure_path, dpi=200, bbox_inches="tight")
    plt.close(fig)


def render_alpha_sensitivity(
    rows: list[dict[str, object]],
    figure_path: Path,
) -> None:
    figure_path.parent.mkdir(parents=True, exist_ok=True)
    mode_order = ["public_only", "concealed_only", "response_only", "both"]
    labels = {
        "public_only": "public-only",
        "concealed_only": "concealed-only",
        "response_only": "response-only",
        "both": "both sites",
    }
    colors = {
        "public_only": "#2ca02c",
        "concealed_only": "#ff7f0e",
        "response_only": "#1f77b4",
        "both": "#d62728",
    }

    fig, axes = plt.subplots(2, 1, figsize=(7.0, 6.0), sharex=True)
    for mode in mode_order:
        mode_rows = [row for row in rows if row["mode"] == mode]
        x = [float(row["alpha"]) for row in mode_rows]
        y_unlinkable = [int(row["unlinkable"]) for row in mode_rows]
        y_tau = [
            DEFAULT_MAX_BUDGET_SESSIONS + 1
            if int(row["tau_priv"]) < 0
            else int(row["tau_priv"])
            for row in mode_rows
        ]
        axes[0].step(x, y_unlinkable, where="post", label=labels[mode], color=colors[mode])
        axes[1].plot(x, y_tau, marker="o", label=labels[mode], color=colors[mode])

    axes[0].set_ylabel("One-session unlinkable")
    axes[0].set_yticks([0, 1], ["no", "yes"])
    axes[0].set_title("Alpha Sensitivity")
    axes[0].grid(alpha=0.25)
    axes[0].legend(frameon=False, ncol=2, fontsize=9)

    axes[1].set_xlabel("alpha")
    axes[1].set_ylabel("tau_priv")
    axes[1].set_yticks(
        list(range(1, DEFAULT_MAX_BUDGET_SESSIONS + 2)),
        [str(v) for v in range(1, DEFAULT_MAX_BUDGET_SESSIONS + 1)] + [">6"],
    )
    axes[1].grid(alpha=0.25)

    fig.tight_layout()
    fig.savefig(figure_path, dpi=200, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run dense boundary and alpha-sensitivity sweeps for the reduced 5G-AKA case study."
    )
    parser.add_argument("--levels", type=int, default=101)
    parser.add_argument("--sigma-decimals", type=int, default=2)
    parser.add_argument("--response-min", type=int, default=20)
    parser.add_argument("--response-max", type=int, default=40)
    parser.add_argument("--response-step", type=int, default=1)
    parser.add_argument(
        "--alpha-values",
        default="0.35,0.40,0.45,0.50,0.55,0.60,0.65,0.70",
    )
    args = parser.parse_args()

    suffix = f"lvl{args.levels}_d{args.sigma_decimals}"
    binary = build_binary(args.levels, args.sigma_decimals)

    response_rows: list[dict[str, object]] = []
    for response_noise in range(args.response_min, args.response_max + 1, args.response_step):
        ablation_summary, ablation_budget = run_model(
            binary,
            [
                "--trace-concealed-noise",
                str(DEFAULT_TRACE_CONCEALED),
                "--trace-response-noise",
                str(float(response_noise)),
                "--max-budget-sessions",
                str(DEFAULT_MAX_BUDGET_SESSIONS),
                "--budget-pairs",
                f"{DEFAULT_TRACE_CONCEALED}:{float(response_noise)}",
            ],
        )
        for mode in ["response_only", "both"]:
            summary_row = pick_representative(ablation_summary, mode)
            budget_row = pick_representative(ablation_budget, mode, tau=True)
            response_rows.append(
                {
                    "mode": mode,
                    "alpha": 0.50,
                    "response_noise": response_noise,
                    "mu_alt": f"{mu_alt(summary_row):.6f}",
                    "a_eff": int(summary_row["a_eff"]),
                    "unlinkable": int(summary_row["unlinkable"]),
                    "tau_priv": int(budget_row["tau_priv"]),
                }
            )

    response_csv = TABLES / f"reduced_5gaka_response_boundary_{suffix}.csv"
    write_csv(
        response_csv,
        ["mode", "alpha", "response_noise", "mu_alt", "a_eff", "unlinkable", "tau_priv"],
        response_rows,
    )
    response_png = FIGURES / f"reduced_5gaka_response_boundary_{suffix}.png"
    render_response_boundary(response_rows, response_png, alpha=0.50)

    alpha_rows: list[dict[str, object]] = []
    for alpha in parse_alpha_values(args.alpha_values):
        ablation_summary, ablation_budget = run_model(
            binary,
            [
                "--alpha",
                f"{alpha:.2f}",
                "--trace-concealed-noise",
                str(DEFAULT_TRACE_CONCEALED),
                "--trace-response-noise",
                str(DEFAULT_TRACE_RESPONSE),
                "--max-budget-sessions",
                str(DEFAULT_MAX_BUDGET_SESSIONS),
            ],
        )
        for mode in ["public_only", "concealed_only", "response_only", "both"]:
            summary_row = pick_representative(ablation_summary, mode)
            budget_row = pick_representative(ablation_budget, mode, tau=True)
            alpha_rows.append(
                {
                    "alpha": f"{alpha:.2f}",
                    "mode": mode,
                    "mu_alt": f"{mu_alt(summary_row):.6f}",
                    "a_eff": int(summary_row["a_eff"]),
                    "unlinkable": int(summary_row["unlinkable"]),
                    "tau_priv": int(budget_row["tau_priv"]),
                }
            )

    alpha_csv = TABLES / f"reduced_5gaka_alpha_sensitivity_{suffix}.csv"
    write_csv(
        alpha_csv,
        ["alpha", "mode", "mu_alt", "a_eff", "unlinkable", "tau_priv"],
        alpha_rows,
    )
    alpha_png = FIGURES / f"reduced_5gaka_alpha_sensitivity_{suffix}.png"
    render_alpha_sensitivity(alpha_rows, alpha_png)

    print(f"response_csv={response_csv}")
    print(f"response_png={response_png}")
    print(f"alpha_csv={alpha_csv}")
    print(f"alpha_png={alpha_png}")


if __name__ == "__main__":
    main()
