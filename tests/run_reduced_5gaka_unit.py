#!/usr/bin/env python3
from __future__ import annotations

import argparse
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
FDY_ROOT = ROOT.parent / "FDY"
FUZZY_DIR = FDY_ROOT / "Murphi3.1" / "fuzzy"
CORE_DIR = ROOT / "core"
TESTS_DIR = ROOT / "tests"
BIN_DIR = TESTS_DIR / "bin"
CPP = TESTS_DIR / "reduced_5gaka_metrics_unit.cpp"
CORE_CPP = CORE_DIR / "reduced_privacy_metrics.cpp"


def run_cmd(cmd: list[str], cwd: Path) -> None:
    proc = subprocess.run(cmd, cwd=str(cwd), text=True, capture_output=True)
    text = proc.stdout + proc.stderr
    if proc.returncode != 0:
        raise SystemExit(
            f"command failed ({proc.returncode}): {' '.join(cmd)}\n{text}"
        )
    if text:
        print(text, end="")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Build and run the reduced 5G-AKA unit tests."
    )
    parser.add_argument("--levels", type=int, default=101)
    parser.add_argument("--sigma-decimals", type=int, default=2)
    args = parser.parse_args()

    BIN_DIR.mkdir(parents=True, exist_ok=True)
    suffix = f"lvl{args.levels}_d{args.sigma_decimals}"
    binary = BIN_DIR / f"reduced_5gaka_metrics_unit_{suffix}"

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
        str(CORE_CPP),
        str(CPP),
        "-o",
        str(binary),
    ]
    run_cmd(compile_cmd, ROOT)
    run_cmd([str(binary)], ROOT)


if __name__ == "__main__":
    main()
