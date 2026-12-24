#!/usr/bin/env python3
"""Reproducible bounded scalability benchmark for the FDY-privacy artefact.

The benchmark deliberately separates:

1. the cumulative-leakage/privacy-map kernel, whose deterministic cost is
   governed by candidate count, session horizon, and the fixed fuzzy domain;
2. explicit-state enumeration, whose cost is governed by reachable states and
   branching.  A generated no-merge tree model makes this growth measurable
   without conflating it with the privacy kernel.

The generated JSON records parameters, tool versions, source hashes, commands,
and raw per-configuration measurements.  It is evidence for this bounded
prototype, not a claim of general protocol-verification tractability.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import platform
import re
import shlex
import statistics
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable


ROOT = Path(__file__).resolve().parents[1]
FDY_ROOT = ROOT.parent / "FDY" / "Murphi3.1"
MU = FDY_ROOT / "src" / "mu"
FUZZY_DIR = FDY_ROOT / "fuzzy"
INCLUDE_DIR = FDY_ROOT / "include"
CORE_DIR = ROOT / "core"
KERNEL_MODEL = ROOT / "models" / "privacy_scalability_benchmark.cpp"
CORE_MODEL = CORE_DIR / "reduced_privacy_metrics.cpp"
DEFAULT_OUTPUT = ROOT / "verify" / "results" / "scalability_benchmark.json"

FULL_LEVELS = [11, 101, 255, 1001]
FULL_CANDIDATES = [2, 8, 32, 128, 512, 2048]
FULL_HORIZONS = [1, 4, 16, 64, 256]
FULL_STATE_CONFIGS = [
    (2, 8),
    (2, 12),
    (2, 16),
    (2, 19),
    (3, 5),
    (3, 8),
    (3, 10),
    (3, 12),
    (4, 4),
    (4, 6),
    (4, 8),
    (4, 9),
]

QUICK_LEVELS = [101]
QUICK_CANDIDATES = [2, 32]
QUICK_HORIZONS = [1, 8]
QUICK_STATE_CONFIGS = [(2, 5), (3, 4)]


def quote_command(command: Iterable[str]) -> str:
    return shlex.join(str(part) for part in command)


def run_command(
    command: list[str],
    cwd: Path,
    *,
    check: bool = True,
) -> tuple[subprocess.CompletedProcess[str], float]:
    start = time.perf_counter()
    process = subprocess.run(
        command,
        cwd=str(cwd),
        text=True,
        capture_output=True,
    )
    elapsed = time.perf_counter() - start
    if check and process.returncode != 0:
        output = process.stdout + process.stderr
        raise RuntimeError(
            f"command failed ({process.returncode}): "
            f"{quote_command(command)}\n{output}"
        )
    return process, elapsed


def parse_key_value_output(text: str) -> dict[str, str]:
    parsed: dict[str, str] = {}
    for raw_line in text.splitlines():
        if "=" not in raw_line:
            continue
        key, value = raw_line.split("=", 1)
        key = key.strip()
        if key:
            parsed[key] = value.strip()
    return parsed


def parse_kernel_output(text: str) -> dict[str, Any]:
    values = parse_key_value_output(text)
    required = {
        "membership_levels",
        "sigma_decimals",
        "candidate_count",
        "session_horizon",
        "trials",
        "iterations_per_trial",
        "median_run_s",
        "min_run_s",
        "max_run_s",
        "median_session_s",
        "checksum",
    }
    missing = sorted(required - values.keys())
    if missing:
        raise ValueError(f"kernel output missing fields: {', '.join(missing)}")
    return {
        "membership_levels": int(values["membership_levels"]),
        "sigma_decimals": int(values["sigma_decimals"]),
        "candidate_count": int(values["candidate_count"]),
        "session_horizon": int(values["session_horizon"]),
        "trials": int(values["trials"]),
        "iterations_per_trial": int(values["iterations_per_trial"]),
        "median_run_s": float(values["median_run_s"]),
        "min_run_s": float(values["min_run_s"]),
        "max_run_s": float(values["max_run_s"]),
        "median_session_s": float(values["median_session_s"]),
        "checksum": float(values["checksum"]),
    }


def parse_murphi_output(text: str) -> dict[str, Any]:
    state_match = re.search(
        r"(\d+)\s+states,\s+(\d+)\s+rules fired in\s+([0-9.]+)s",
        text,
    )
    bits_match = re.search(r"size of each state is\s+(\d+)\s+bits", text)
    if not state_match or not bits_match:
        raise ValueError("could not parse Murphi state count/runtime output")
    return {
        "states": int(state_match.group(1)),
        "transitions": int(state_match.group(2)),
        "reported_runtime_s": float(state_match.group(3)),
        "state_bits": int(bits_match.group(1)),
        "status": "pass" if "No error found." in text else "unknown",
    }


def geometric_state_count(branching: int, horizon: int) -> int:
    if branching <= 0 or horizon < 0:
        raise ValueError("branching must be positive and horizon non-negative")
    if branching == 1:
        return horizon + 1
    return (branching ** (horizon + 1) - 1) // (branching - 1)


def render_branch_model(branching: int, horizon: int) -> str:
    if branching < 2:
        raise ValueError("generated branching benchmark requires branching >= 2")
    if horizon <= 0:
        raise ValueError("generated branching benchmark requires horizon > 0")
    max_history = branching**horizon - 1
    return f"""\
-- Generated by scripts/run_scalability_benchmark.py.
-- Each choice is retained in history, so distinct paths never merge.
const
  HORIZON: {horizon};
  BRANCHING: {branching};
  MAX_HISTORY: {max_history};

type
  SessionCount: 0..HORIZON;
  Choice: 0..BRANCHING-1;
  HistoryCode: 0..MAX_HISTORY;
  PayloadIndex: 0..12;
  ByteValue: 0..255;

var
  session: SessionCount;
  history: HistoryCode;
  -- Fixed payload makes the encoded state approximately the size of the
  -- current paired 5G-AKA state while leaving branch growth isolated.
  payload: array[PayloadIndex] of ByteValue;

startstate
  session := 0;
  history := 0;
  for index: PayloadIndex do
    payload[index] := 0;
  end;
end;

ruleset choice: Choice do
  rule "advance one bounded session"
    session < HORIZON
  ==>
  begin
    history := history * BRANCHING + choice;
    session := session + 1;
  end;
endruleset;

invariant "session remains bounded"
  session <= HORIZON;
"""


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def first_line(command: list[str], cwd: Path) -> str:
    process, _ = run_command(command, cwd, check=False)
    text = (process.stdout + process.stderr).strip()
    return text.splitlines()[0] if text else ""


def first_matching_line(
    command: list[str], cwd: Path, pattern: str
) -> str:
    process, _ = run_command(command, cwd, check=False)
    matcher = re.compile(pattern)
    for line in (process.stdout + process.stderr).splitlines():
        if matcher.search(line):
            return line.strip()
    return ""


def physical_memory_bytes() -> int | None:
    try:
        pages = os.sysconf("SC_PHYS_PAGES")
        page_size = os.sysconf("SC_PAGE_SIZE")
        return int(pages) * int(page_size)
    except (OSError, ValueError):
        return None


def environment_record(compiler: str) -> dict[str, Any]:
    return {
        "platform": platform.platform(),
        "machine": platform.machine(),
        "processor": platform.processor(),
        "logical_cpus": os.cpu_count(),
        "physical_memory_bytes": physical_memory_bytes(),
        "python": platform.python_version(),
        "compiler": first_line([compiler, "--version"], ROOT),
        "murphi": first_matching_line(
            [str(MU), "-h"], ROOT, r"Murphi Release"
        ),
    }


def compile_kernel(
    compiler: str,
    levels: int,
    sigma_decimals: int,
    binary: Path,
) -> tuple[list[str], float]:
    command = [
        compiler,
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
        str(KERNEL_MODEL),
        "-o",
        str(binary),
    ]
    _, elapsed = run_command(command, ROOT)
    return command, elapsed


def run_kernel_matrix(
    compiler: str,
    work_dir: Path,
    levels: list[int],
    candidate_counts: list[int],
    horizons: list[int],
    trials: int,
    min_sample_ms: float,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    results: list[dict[str, Any]] = []
    builds: list[dict[str, Any]] = []
    for membership_levels in levels:
        binary = work_dir / f"privacy_kernel_lvl{membership_levels}_d2"
        compile_command, compile_s = compile_kernel(
            compiler, membership_levels, 2, binary
        )
        builds.append(
            {
                "membership_levels": membership_levels,
                "sigma_decimals": 2,
                "compile_wall_s": compile_s,
                "command": quote_command(compile_command),
            }
        )
        for candidate_count in candidate_counts:
            for horizon in horizons:
                command = [
                    str(binary),
                    "--candidates",
                    str(candidate_count),
                    "--sessions",
                    str(horizon),
                    "--trials",
                    str(trials),
                    "--min-sample-ms",
                    str(min_sample_ms),
                ]
                process, process_wall_s = run_command(command, ROOT)
                row = parse_kernel_output(process.stdout)
                row["process_wall_s"] = process_wall_s
                row["command"] = (
                    f"<kernel-binary-lvl{membership_levels}-d2> "
                    + quote_command(command[1:])
                )
                results.append(row)
    return results, builds


def run_state_space_matrix(
    compiler: str,
    work_dir: Path,
    configs: list[tuple[int, int]],
    trials: int,
    memory_mb: int,
) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for branching, horizon in configs:
        stem = f"branch_b{branching}_h{horizon}"
        model = work_dir / f"{stem}.m"
        model.write_text(render_branch_model(branching, horizon), encoding="utf-8")

        translate_command = [str(MU), model.name]
        _, translate_s = run_command(translate_command, work_dir)
        generated_cpp = work_dir / f"{stem}.C"
        binary = work_dir / f"{stem}_verifier"
        compile_command = [
            compiler,
            "-std=c++11",
            "-O2",
            str(generated_cpp),
            "-I",
            str(INCLUDE_DIR),
            "-o",
            str(binary),
        ]
        _, compile_s = run_command(compile_command, work_dir)

        wall_samples: list[float] = []
        reported_samples: list[float] = []
        parsed_samples: list[dict[str, Any]] = []
        run_command_display = [
            f"<{stem}_verifier>",
            "-ndl",
            "-pn",
            f"-m{memory_mb}",
        ]
        for _ in range(trials):
            process, wall_s = run_command(
                [str(binary), "-ndl", "-pn", f"-m{memory_mb}"],
                work_dir,
            )
            parsed = parse_murphi_output(process.stdout + process.stderr)
            parsed_samples.append(parsed)
            wall_samples.append(wall_s)
            reported_samples.append(parsed["reported_runtime_s"])

        expected_states = geometric_state_count(branching, horizon)
        actual_states = {sample["states"] for sample in parsed_samples}
        if actual_states != {expected_states}:
            raise RuntimeError(
                f"{stem}: expected {expected_states} states, got "
                f"{sorted(actual_states)}"
            )
        statuses = {sample["status"] for sample in parsed_samples}
        if statuses != {"pass"}:
            raise RuntimeError(f"{stem}: unexpected verifier statuses {statuses}")

        representative = parsed_samples[0]
        results.append(
            {
                "branching": branching,
                "session_horizon": horizon,
                "expected_states": expected_states,
                "states": representative["states"],
                "transitions": representative["transitions"],
                "state_bits": representative["state_bits"],
                "trials": trials,
                "median_wall_s": statistics.median(wall_samples),
                "min_wall_s": min(wall_samples),
                "max_wall_s": max(wall_samples),
                "median_reported_runtime_s": statistics.median(
                    reported_samples
                ),
                "translate_wall_s": translate_s,
                "compile_wall_s": compile_s,
                "memory_limit_mb": memory_mb,
                "status": representative["status"],
                "translate_command": quote_command(translate_command),
                "compile_command": (
                    f"{compiler} -std=c++11 -O2 <{stem}.C> "
                    f"-I {shlex.quote(str(INCLUDE_DIR))} -o <{stem}_verifier>"
                ),
                "run_command": quote_command(run_command_display),
            }
        )
    return results


def positive_int(text: str) -> int:
    value = int(text)
    if value <= 0:
        raise argparse.ArgumentTypeError("value must be positive")
    return value


def positive_float(text: str) -> float:
    value = float(text)
    if not math.isfinite(value) or value <= 0.0:
        raise argparse.ArgumentTypeError("value must be finite and positive")
    return value


def build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Benchmark bounded FDY-privacy kernel and explicit-state scaling."
        )
    )
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--compiler", default="g++")
    parser.add_argument("--quick", action="store_true")
    parser.add_argument("--skip-kernel", action="store_true")
    parser.add_argument("--skip-state-space", action="store_true")
    parser.add_argument("--kernel-trials", type=positive_int, default=5)
    parser.add_argument(
        "--min-sample-ms", type=positive_float, default=30.0
    )
    parser.add_argument("--state-trials", type=positive_int, default=3)
    parser.add_argument("--state-memory-mb", type=positive_int, default=512)
    return parser


def main() -> None:
    args = build_argument_parser().parse_args()
    if args.skip_kernel and args.skip_state_space:
        raise SystemExit("both benchmark components were skipped")
    if not KERNEL_MODEL.is_file():
        raise SystemExit(f"missing kernel benchmark source: {KERNEL_MODEL}")
    if not MU.is_file() and not args.skip_state_space:
        raise SystemExit(f"missing Murphi translator: {MU}")

    levels = QUICK_LEVELS if args.quick else FULL_LEVELS
    candidate_counts = QUICK_CANDIDATES if args.quick else FULL_CANDIDATES
    horizons = QUICK_HORIZONS if args.quick else FULL_HORIZONS
    state_configs = (
        QUICK_STATE_CONFIGS if args.quick else FULL_STATE_CONFIGS
    )

    kernel_results: list[dict[str, Any]] = []
    kernel_builds: list[dict[str, Any]] = []
    state_results: list[dict[str, Any]] = []
    benchmark_start = time.perf_counter()
    with tempfile.TemporaryDirectory(prefix="fdy_privacy_scalability_") as tmp:
        work_dir = Path(tmp)
        if not args.skip_kernel:
            kernel_results, kernel_builds = run_kernel_matrix(
                args.compiler,
                work_dir,
                levels,
                candidate_counts,
                horizons,
                args.kernel_trials,
                args.min_sample_ms,
            )
        if not args.skip_state_space:
            state_results = run_state_space_matrix(
                args.compiler,
                work_dir,
                state_configs,
                args.state_trials,
                args.state_memory_mb,
            )
    total_wall_s = time.perf_counter() - benchmark_start

    source_paths = [
        Path(__file__).resolve(),
        KERNEL_MODEL,
        CORE_MODEL,
        CORE_DIR / "reduced_privacy_metrics.h",
        FUZZY_DIR / "fuzzy_number.cpp",
        FUZZY_DIR / "fuzzy_number.h",
        FUZZY_DIR / "fuzzy_ops.cpp",
        FUZZY_DIR / "fuzzy_ops.h",
    ]
    record = {
        "schema_version": 1,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "scope": (
            "Bounded prototype benchmark. Kernel measurements cover cumulative "
            "leakage and privacy-map evaluation; generated Murphi measurements "
            "isolate no-merge explicit-state branching. They do not establish "
            "tractability for unbounded sessions or full protocol models."
        ),
        "invocation": quote_command([sys.executable, *sys.argv]),
        "environment": environment_record(args.compiler),
        "parameters": {
            "quick": args.quick,
            "membership_levels": levels if not args.skip_kernel else [],
            "sigma_decimals": 2,
            "candidate_counts": candidate_counts
            if not args.skip_kernel
            else [],
            "kernel_session_horizons": horizons
            if not args.skip_kernel
            else [],
            "kernel_trials": args.kernel_trials,
            "min_sample_ms": args.min_sample_ms,
            "state_space_configs": [
                {"branching": branching, "session_horizon": horizon}
                for branching, horizon in state_configs
            ]
            if not args.skip_state_space
            else [],
            "state_trials": args.state_trials,
            "state_memory_mb": args.state_memory_mb,
            "state_payload_slots": 13,
            "fuzzy_domain_points": 256,
        },
        "method": {
            "kernel": (
                "Candidates are constructed before timing. One bounded session "
                "performs two LeakInformation updates, one PrivacyMap over all "
                "candidates, and one alpha-support scan. Iterations are calibrated "
                "to the minimum sample duration; the median of independent timed "
                "trials is reported."
            ),
            "explicit_state": (
                "A generated Murphi model retains every branch choice in a base-b "
                "history code, preventing path merging. A fixed 13-slot payload "
                "keeps encoded state size close to the current paired 5G-AKA model. "
                "The exact reachable-state count is sum_{i=0}^H b^i. Translation "
                "and compilation are excluded from median verifier wall time and "
                "reported separately."
            ),
        },
        "source_sha256": {
            str(path.relative_to(ROOT.parent)): sha256_file(path)
            for path in source_paths
        },
        "kernel_builds": kernel_builds,
        "kernel_results": kernel_results,
        "explicit_state_results": state_results,
        "validation": {
            "kernel_rows": len(kernel_results),
            "state_space_rows": len(state_results),
            "all_kernel_checksums_finite": all(
                math.isfinite(row["checksum"]) for row in kernel_results
            ),
            "all_state_counts_match": all(
                row["states"] == row["expected_states"]
                for row in state_results
            ),
            "all_state_runs_pass": all(
                row["status"] == "pass" for row in state_results
            ),
        },
        "total_benchmark_wall_s": total_wall_s,
    }

    output = args.output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(record, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(f"output={output}")
    print(f"kernel_rows={len(kernel_results)}")
    print(f"state_space_rows={len(state_results)}")
    print(f"total_benchmark_wall_s={total_wall_s:.6f}")


if __name__ == "__main__":
    main()
