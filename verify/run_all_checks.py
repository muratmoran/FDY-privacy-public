#!/usr/bin/env python3
from __future__ import annotations

import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def run_cmd(cmd: list[str]) -> None:
    proc = subprocess.run(cmd, cwd=str(ROOT), text=True, capture_output=True)
    text = proc.stdout + proc.stderr
    if text:
        print(text, end="")
    if proc.returncode != 0:
        raise SystemExit(
            f"command failed ({proc.returncode}): {' '.join(cmd)}"
        )


def main() -> None:
    run_cmd([sys.executable, "tests/run_reduced_5gaka_property.py"])
    run_cmd(
        [
            sys.executable,
            "tests/run_reduced_5gaka_unit.py",
            "--levels",
            "101",
            "--sigma-decimals",
            "2",
        ]
    )
    run_cmd(
        [
            sys.executable,
            "tests/run_reduced_5gaka_unit.py",
            "--levels",
            "255",
            "--sigma-decimals",
            "2",
        ]
    )
    run_cmd([sys.executable, "tests/run_reduced_5gaka_sanitized.py"])
    run_cmd([sys.executable, "verify/check_reduced_5gaka_matrix.py"])
    for levels in ("101", "255"):
        for sigma_decimals in ("2", "4"):
            run_cmd(
                [
                    sys.executable,
                    "verify/check_reduced_5gaka_multicandidate.py",
                    "--levels",
                    levels,
                    "--sigma-decimals",
                    sigma_decimals,
                ]
            )
            run_cmd(
                [
                    sys.executable,
                    "verify/check_toy_privacy.py",
                    "--levels",
                    levels,
                    "--sigma-decimals",
                    sigma_decimals,
                ]
            )


if __name__ == "__main__":
    main()
