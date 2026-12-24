#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "run_scalability_benchmark.py"
SPEC = importlib.util.spec_from_file_location("scalability_benchmark", SCRIPT)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError(f"could not load {SCRIPT}")
BENCHMARK = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(BENCHMARK)


class ScalabilityBenchmarkTests(unittest.TestCase):
    def test_geometric_state_count(self) -> None:
        self.assertEqual(BENCHMARK.geometric_state_count(1, 7), 8)
        self.assertEqual(BENCHMARK.geometric_state_count(2, 8), 511)
        self.assertEqual(BENCHMARK.geometric_state_count(3, 5), 364)
        self.assertEqual(BENCHMARK.geometric_state_count(4, 4), 341)
        with self.assertRaises(ValueError):
            BENCHMARK.geometric_state_count(0, 2)

    def test_render_branch_model_retains_path_history(self) -> None:
        text = BENCHMARK.render_branch_model(3, 5)
        self.assertIn("HORIZON: 5;", text)
        self.assertIn("BRANCHING: 3;", text)
        self.assertIn("MAX_HISTORY: 242;", text)
        self.assertIn("history := history * BRANCHING + choice;", text)
        with self.assertRaises(ValueError):
            BENCHMARK.render_branch_model(1, 5)

    def test_parse_kernel_output(self) -> None:
        text = """\
membership_levels=101
sigma_decimals=2
candidate_count=32
session_horizon=8
trials=5
iterations_per_trial=99
median_run_s=0.00125
min_run_s=0.00120
max_run_s=0.00130
median_session_s=0.00015625
checksum=1234.5
"""
        parsed = BENCHMARK.parse_kernel_output(text)
        self.assertEqual(parsed["candidate_count"], 32)
        self.assertEqual(parsed["session_horizon"], 8)
        self.assertAlmostEqual(parsed["median_run_s"], 0.00125)

    def test_parse_murphi_output(self) -> None:
        text = """\
The size of each state is 64 bits (rounded up to 16 bytes).
No error found.
131071 states, 131070 rules fired in 0.30s.
"""
        parsed = BENCHMARK.parse_murphi_output(text)
        self.assertEqual(parsed["states"], 131071)
        self.assertEqual(parsed["transitions"], 131070)
        self.assertEqual(parsed["state_bits"], 64)
        self.assertEqual(parsed["status"], "pass")

    def test_missing_kernel_field_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            BENCHMARK.parse_kernel_output("membership_levels=101\n")


if __name__ == "__main__":
    unittest.main()
