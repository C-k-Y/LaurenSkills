"""Offline behavioral checks; run with python -m unittest discover -s tests."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class PairReportTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT / "examples/pair.json").read_text(encoding="utf-8"))
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.record = Path(folder.name) / "pair.json"

    def run_cli(self):
        self.record.write_text(json.dumps(self.data), encoding="utf-8")
        return subprocess.run([sys.executable, str(ROOT / "scripts/compare_pair.py"), str(self.record)],
                              capture_output=True, text=True, check=False)

    def report(self):
        result = self.run_cli()
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def rejected(self, message):
        result = self.run_cli()
        self.assertEqual(result.returncode, 2)
        self.assertIn(message, result.stderr)
        self.assertFalse(result.stdout)

    def test_recompute(self):
        result = self.report()
        self.assertEqual(result["evidence_type"], "fixture")
        self.assertEqual(result["baseline"]["accuracy_pct"], 75)
        self.assertEqual(result["quantized"]["missing"], 1)
        self.assertEqual(result["accuracy_delta_pp"], 0)
        self.assertEqual(result["throughput_ratio"], 1.25)
        self.assertEqual(result["threshold_status"], "pass")

    def test_boundaries_and_regression(self):
        self.data["thresholds"]["min_throughput_ratio"] = 1.25
        self.assertEqual(self.report()["threshold_status"], "pass")
        self.data["quantized"]["accuracy"]["cases"][self.data["holdout_ids"][0]] = "incorrect"
        self.assertEqual(self.report()["threshold_status"], "fail")
        self.data["thresholds"]["max_accuracy_loss_pp"] = 25
        self.assertEqual(self.report()["threshold_status"], "pass")

    def test_same_loaded_weights(self):
        quant = self.data["quantized"]
        quant["weights_sha256"] = quant["loaded_weights_sha256"] = self.data["baseline"]["weights_sha256"]
        self.rejected("same weights")

    def test_actual_binding_mismatch(self):
        self.data["quantized"]["loaded_weights_sha256"] = self.data["baseline"]["weights_sha256"]
        self.rejected("loaded different weights")

    def test_wrong_parent(self):
        self.data["quantized"]["parent_weights_sha256"] = "f" * 64
        self.rejected("different parent")

    def test_holdout_leak(self):
        self.data["calibration_ids"].append(self.data["holdout_ids"][0])
        self.rejected("contaminated holdout")

    def test_missing_from_both_runs(self):
        for side in ("baseline", "quantized"):
            del self.data[side]["accuracy"]["cases"][self.data["holdout_ids"][0]]
        self.rejected("sample IDs differ")

    def test_comparability(self):
        for key in ("hardware_runtime_sha256", "workload_sha256", "accuracy_protocol_sha256"):
            with self.subTest(key=key):
                previous = self.data["quantized"][key]
                self.data["quantized"][key] = "f" * 64
                self.rejected(key)
                self.data["quantized"][key] = previous

    def test_budgeted_run_with_failed_request(self):
        self.data["quantized"]["performance"]["succeeded"] -= 1
        result = self.report()
        self.assertEqual(result["quantized"]["failed_requests"], 1)
        self.assertEqual(result["threshold_status"], "incomplete")

    def test_no_thresholds(self):
        del self.data["thresholds"]
        self.assertEqual(self.report()["threshold_status"], "not_assessed")

    def test_no_baseline_tokens(self):
        self.data["baseline"]["performance"]["output_tokens"] = 0
        result = self.report()
        self.assertIsNone(result["throughput_ratio"])
        self.assertEqual(result["threshold_status"], "incomplete")

    def test_reused_run(self):
        self.data["quantized"]["performance"]["run_id"] = self.data["baseline"]["performance"]["run_id"]
        self.rejected("reused run_id")

    def test_demo_cannot_be_relabelled_as_measured(self):
        self.data["evidence_type"] = "measurement"
        self.rejected("fixture evidence")
