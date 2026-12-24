#!/usr/bin/env python3
from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
FDY_ROOT = ROOT.parent / "FDY"
FUZZY_DIR = FDY_ROOT / "Murphi3.1" / "fuzzy"
CORE_DIR = ROOT / "core"
MODELS_DIR = ROOT / "models"
TESTS_DIR = ROOT / "tests"
BIN_DIR = TESTS_DIR / "bin"

UNIT_CPP = TESTS_DIR / "reduced_5gaka_metrics_unit.cpp"
CORE_CPP = CORE_DIR / "reduced_privacy_metrics.cpp"
MODEL_CPP = MODELS_DIR / "reduced_5gaka_privacy_experiment.cpp"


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
    BIN_DIR.mkdir(parents=True, exist_ok=True)
    common_flags = [
        "-std=c++17",
        "-O1",
        "-g",
        "-Wall",
        "-Wextra",
        "-Wconversion",
        "-Werror",
        "-fsanitize=address,undefined",
        "-fno-omit-frame-pointer",
        "-I",
        str(FUZZY_DIR),
        "-I",
        str(CORE_DIR),
    ]

    unit_binary = BIN_DIR / "reduced_5gaka_metrics_unit_sanitized"
    run_cmd(
        [
            "g++",
            *common_flags,
            str(FUZZY_DIR / "fuzzy_number.cpp"),
            str(FUZZY_DIR / "fuzzy_ops.cpp"),
            str(CORE_CPP),
            str(UNIT_CPP),
            "-o",
            str(unit_binary),
        ],
        ROOT,
    )
    run_cmd([str(unit_binary)], ROOT)

    model_binary = BIN_DIR / "reduced_5gaka_privacy_experiment_sanitized"
    run_cmd(
        [
            "g++",
            *common_flags,
            str(FUZZY_DIR / "fuzzy_number.cpp"),
            str(FUZZY_DIR / "fuzzy_ops.cpp"),
            str(CORE_CPP),
            str(MODEL_CPP),
            "-o",
            str(model_binary),
        ],
        ROOT,
    )

    with tempfile.TemporaryDirectory(dir=str(ROOT / "results")) as tmp_dir_name:
        tmp_dir = Path(tmp_dir_name)
        run_cmd(
            [
                str(model_binary),
                str(tmp_dir / "trace.csv"),
                str(tmp_dir / "summary.csv"),
                str(tmp_dir / "budget.csv"),
                str(tmp_dir / "ablation_summary.csv"),
                str(tmp_dir / "ablation_budget.csv"),
            ],
            ROOT,
        )


if __name__ == "__main__":
    main()
