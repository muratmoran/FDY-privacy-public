#!/usr/bin/env python3
from __future__ import annotations

import argparse
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
FDY_ROOT = ROOT.parent / "FDY"
FUZZY_DIR = FDY_ROOT / "Murphi3.1" / "fuzzy"
CORE_DIR = ROOT / "core"
MODEL = ROOT / "models" / "reduced_5gaka_privacy_experiment.cpp"
CORE_MODEL = CORE_DIR / "reduced_privacy_metrics.cpp"
RESULTS = ROOT / "results"
TABLES = RESULTS / "tables"
LOGS = RESULTS / "logs"
BIN = RESULTS / "bin"


def run_cmd(cmd: list[str], cwd: Path, log_path: Path) -> None:
    proc = subprocess.run(cmd, cwd=str(cwd), text=True, capture_output=True)
    text = proc.stdout + proc.stderr
    log_path.write_text(text, encoding="utf-8")
    if proc.returncode != 0:
        raise SystemExit(
            f"command failed ({proc.returncode}): {' '.join(cmd)}; see {log_path}"
        )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Build and run the reduced 5G-AKA privacy experiments."
    )
    parser.add_argument("--levels", type=int, default=101)
    parser.add_argument("--sigma-decimals", type=int, default=2)
    args = parser.parse_args()

    TABLES.mkdir(parents=True, exist_ok=True)
    LOGS.mkdir(parents=True, exist_ok=True)
    BIN.mkdir(parents=True, exist_ok=True)

    suffix = f"lvl{args.levels}_d{args.sigma_decimals}"
    binary = BIN / f"reduced_5gaka_privacy_experiment_{suffix}"
    trace_csv = TABLES / f"reduced_5gaka_trace_{suffix}.csv"
    summary_csv = TABLES / f"reduced_5gaka_summary_{suffix}.csv"
    budget_csv = TABLES / f"reduced_5gaka_budget_{suffix}.csv"
    ablation_summary_csv = TABLES / f"reduced_5gaka_ablation_summary_{suffix}.csv"
    ablation_budget_csv = TABLES / f"reduced_5gaka_ablation_budget_{suffix}.csv"

    compile_cmd = [
        "g++",
        "-std=c++17",
        "-O2",
        f"-DFDY_MEMBERSHIP_LEVELS={args.levels}",
        f"-DFDY_SIGMA_DECIMALS={args.sigma_decimals}",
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
    run_cmd(compile_cmd, ROOT, LOGS / f"build_reduced_5gaka_{suffix}.log")

    run_cmd(
        [
            str(binary),
            str(trace_csv),
            str(summary_csv),
            str(budget_csv),
            str(ablation_summary_csv),
            str(ablation_budget_csv),
        ],
        ROOT,
        LOGS / f"run_reduced_5gaka_{suffix}.log",
    )

    print(f"trace_csv={trace_csv}")
    print(f"summary_csv={summary_csv}")
    print(f"budget_csv={budget_csv}")
    print(f"ablation_summary_csv={ablation_summary_csv}")
    print(f"ablation_budget_csv={ablation_budget_csv}")


if __name__ == "__main__":
    main()
