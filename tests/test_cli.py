from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class CLITests(unittest.TestCase):
    def test_sample_runs_and_writes_artifacts(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "dispatch.csv"
            report = Path(directory) / "summary.json"
            completed = subprocess.run(
                [
                    sys.executable, str(ROOT / "main.py"),
                    "--input", str(ROOT / "examples" / "city_load.csv"),
                    "--output", str(output), "--report", str(report),
                ],
                cwd=ROOT, capture_output=True, text=True, check=False,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertTrue(output.exists())
            self.assertTrue(report.exists())
            summary = json.loads(report.read_text(encoding="utf-8"))
            self.assertEqual(summary["zones"], 2)
            self.assertEqual(summary["intervals"], 24)
            self.assertIn("optimized_peak_grid_kw", summary)

    def test_output_cannot_overwrite_input(self) -> None:
        input_file = ROOT / "examples" / "city_load.csv"
        original = input_file.read_bytes()
        completed = subprocess.run(
            [
                sys.executable, str(ROOT / "main.py"),
                "--input", str(input_file), "--output", str(input_file),
            ],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )
        self.assertEqual(completed.returncode, 2)
        self.assertIn("--output must not overwrite --input", completed.stderr)
        self.assertEqual(input_file.read_bytes(), original)

    def test_missing_input_returns_error(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            completed = subprocess.run(
                [
                    sys.executable, str(ROOT / "main.py"),
                    "--input", str(Path(directory) / "missing.csv"),
                    "--output", str(Path(directory) / "result.csv"),
                ],
                cwd=ROOT, capture_output=True, text=True, check=False,
            )
            self.assertEqual(completed.returncode, 2)
            self.assertIn("cannot read input", completed.stderr)


if __name__ == "__main__":
    unittest.main()
