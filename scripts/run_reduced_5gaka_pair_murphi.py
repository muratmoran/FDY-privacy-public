#!/usr/bin/env python3
from __future__ import annotations

import csv
import re
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
FDY_ROOT = ROOT.parent / "FDY" / "Murphi3.1"
MU = FDY_ROOT / "src" / "mu"
FUZZY_DIR = FDY_ROOT / "fuzzy"
INCLUDE_DIR = FDY_ROOT / "include"

MODELS = ROOT / "models"
GENERATED = MODELS / "generated"
RESULTS = ROOT / "results"
LOGS = RESULTS / "logs"
TABLES = RESULTS / "tables"
BIN = RESULTS / "bin"
TEMPLATE = MODELS / "reduced_5gaka_pair_template.m"


def run_cmd(cmd: list[str], cwd: Path, log_path: Path, check: bool = True) -> str:
    proc = subprocess.run(cmd, cwd=str(cwd), text=True, capture_output=True)
    text = proc.stdout + proc.stderr
    log_path.write_text(text, encoding="utf-8")
    if check and proc.returncode != 0:
        raise SystemExit(
            f"command failed ({proc.returncode}): {' '.join(cmd)}; see {log_path}"
        )
    return text


def materialize_model(
    target: Path,
    enable_target_concealed_leaks: bool,
    enable_target_response_leaks: bool,
) -> None:
    text = TEMPLATE.read_text(encoding="utf-8")
    text = text.replace(
        "__ENABLE_TARGET_CONCEALED_LEAKS__",
        "true" if enable_target_concealed_leaks else "false",
    )
    text = text.replace(
        "__ENABLE_TARGET_RESPONSE_LEAKS__",
        "true" if enable_target_response_leaks else "false",
    )
    target.write_text(text, encoding="utf-8")


def write_driver(driver_path: Path, model_stem: str) -> None:
    driver_path.write_text(
        f'#include "generated/{model_stem}.C"\n'
        '#include "reduced_5gaka_pair_driver_common.h"\n',
        encoding="utf-8",
    )


def parse_verifier_output(text: str) -> dict[str, object]:
    status = "unknown"
    invariant = ""
    if "No error found." in text:
        status = "pass"
    else:
        match = re.search(r'Invariant\s+"([^"]+)"\s+failed\.', text)
        if match:
            status = "fail"
            invariant = match.group(1)

    size_match = re.search(r"size of each state is\s+(\d+)\s+bits", text)
    run_match = re.search(r"(\d+) states,\s+(\d+) rules fired in\s+([0-9.]+)s", text)
    return {
        "status": status,
        "invariant": invariant,
        "states": int(run_match.group(1)) if run_match else -1,
        "rules": int(run_match.group(2)) if run_match else -1,
        "runtime_s": float(run_match.group(3)) if run_match else -1.0,
        "state_bits": int(size_match.group(1)) if size_match else -1,
    }


def write_summary(rows: list[dict[str, object]]) -> None:
    path = TABLES / "reduced_5gaka_pair_murphi_summary.csv"
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=[
                "model",
                "concealed_site",
                "response_site",
                "status",
                "invariant",
                "states",
                "rules",
                "runtime_s",
                "state_bits",
            ],
        )
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def main() -> None:
    GENERATED.mkdir(parents=True, exist_ok=True)
    LOGS.mkdir(parents=True, exist_ok=True)
    TABLES.mkdir(parents=True, exist_ok=True)
    BIN.mkdir(parents=True, exist_ok=True)

    modes = [
        {"suffix": "safe", "concealed": False, "response": False},
        {"suffix": "concealed_only", "concealed": True, "response": False},
        {"suffix": "response_only", "concealed": False, "response": True},
        {"suffix": "leaky", "concealed": True, "response": True},
    ]

    rows = []
    for mode in modes:
        model_stem = f"reduced_5gaka_pair_{mode['suffix']}"
        model_path = GENERATED / f"{model_stem}.m"
        driver_path = MODELS / f"{model_stem}_driver.cpp"
        binary = BIN / f"{model_stem}_verifier"

        materialize_model(
            model_path,
            enable_target_concealed_leaks=mode["concealed"],
            enable_target_response_leaks=mode["response"],
        )
        write_driver(driver_path, model_stem)

        run_cmd(
            [str(MU), str(model_path)],
            GENERATED,
            LOGS / f"mu_{model_stem}.log",
        )

        compile_cmd = [
            "g++",
            "-std=c++11",
            "-O2",
            "-DFDY_MEMBERSHIP_LEVELS=101",
            "-DFDY_SIGMA_DECIMALS=2",
            str(driver_path),
            str(ROOT / "core" / "reduced_privacy_metrics.cpp"),
            str(FUZZY_DIR / "fuzzy_number.cpp"),
            str(FUZZY_DIR / "fuzzy_ops.cpp"),
            "-I",
            str(INCLUDE_DIR),
            "-I",
            str(FUZZY_DIR),
            "-I",
            str(ROOT / "core"),
            "-o",
            str(binary),
        ]
        run_cmd(compile_cmd, ROOT, LOGS / f"build_{model_stem}.log")

        verifier_out = run_cmd(
            [str(binary), "-ndl", "-pr", "-m1024"],
            ROOT,
            LOGS / f"run_{model_stem}.log",
            check=False,
        )
        parsed = parse_verifier_output(verifier_out)
        parsed["model"] = f"paired_{mode['suffix']}"
        parsed["concealed_site"] = 1 if mode["concealed"] else 0
        parsed["response_site"] = 1 if mode["response"] else 0
        rows.append(parsed)

        if parsed["status"] == "fail":
            run_cmd(
                [str(binary), "-tv", "-tf", "-m1024"],
                ROOT,
                LOGS / f"trace_{model_stem}.log",
                check=False,
            )

    write_summary(rows)

    print(f"summary_csv={TABLES / 'reduced_5gaka_pair_murphi_summary.csv'}")
    print(f"safe_log={LOGS / 'run_reduced_5gaka_pair_safe.log'}")
    print(f"concealed_log={LOGS / 'run_reduced_5gaka_pair_concealed_only.log'}")
    print(f"response_log={LOGS / 'run_reduced_5gaka_pair_response_only.log'}")
    print(f"leaky_log={LOGS / 'run_reduced_5gaka_pair_leaky.log'}")


if __name__ == "__main__":
    main()
