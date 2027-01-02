import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from resilience_lab.simulation import Observation, build_report, diagnose, format_report, observation_from_dict, run_scenario


class SimulationTests(unittest.TestCase):
    def test_each_scenario_produces_expected_hypothesis(self):
        expectations = {
            "healthy": "no anomaly detected",
            "process-restarts": "process restart detected",
            "high-cpu": "high CPU usage",
            "high-memory": "high memory usage",
        }
        for scenario, hypothesis in expectations.items():
            with self.subTest(scenario=scenario):
                report = run_scenario(scenario)
                self.assertEqual(report["diagnosis"]["hypothesis"], hypothesis)
                self.assertEqual(report["actions_executed"], [])
                self.assertEqual(report["mode"], "simulation")

    def test_thresholds_and_precedence(self):
        self.assertEqual(diagnose(Observation("api", 0, 89, 89)).hypothesis, "no anomaly detected")
        self.assertEqual(diagnose(Observation("api", 1, 90, 90)).hypothesis, "high memory usage")
        self.assertEqual(diagnose(Observation("api", 0, 90, 0)).hypothesis, "high CPU usage")

    def test_cli_emits_json(self):
        result = subprocess.run(
            [sys.executable, "-m", "resilience_lab.cli", "--scenario", "high-cpu"],
            capture_output=True, text=True, check=True,
        )
        self.assertEqual(json.loads(result.stdout)["diagnosis"]["hypothesis"], "high CPU usage")

    def test_cli_rejects_unknown_scenario(self):
        result = subprocess.run(
            [sys.executable, "-m", "resilience_lab.cli", "--scenario", "unknown"],
            capture_output=True, text=True,
        )
        self.assertNotEqual(result.returncode, 0)

    def test_observation_validation(self):
        valid = {"service": "api", "restart_count": 1, "cpu_percent": 90, "memory_percent": 20}
        self.assertEqual(observation_from_dict(valid).service, "api")
        for change in ({"restart_count": True}, {"cpu_percent": 101}, {"memory_percent": -1},
                       {"service": " "}, {"cpu_percent": 2.5}, {"extra": 1}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                observation_from_dict({**valid, **change})
        with self.assertRaises(ValueError):
            observation_from_dict({"service": "api"})

    def test_cli_observation_examples(self):
        examples = Path(__file__).resolve().parents[1] / "examples"
        for filename, hypothesis in [
            ("healthy.json", "no anomaly detected"),
            ("process-restarts.json", "process restart detected"),
            ("high-memory.json", "high memory usage"),
            ("high-cpu.json", "high CPU usage"),
        ]:
            with self.subTest(filename=filename):
                path = examples / filename
                result = subprocess.run(
                    [sys.executable, "-m", "resilience_lab.cli", "--file", str(path)],
                    capture_output=True, text=True, check=True,
                )
                report = json.loads(result.stdout)
                self.assertEqual(report["observation"], json.loads(path.read_text(encoding="utf-8")))
                self.assertEqual(report["diagnosis"]["hypothesis"], hypothesis)
                self.assertIsNone(report["scenario"])
                self.assertEqual(report["mode"], "simulation")
                self.assertEqual(report["actions_executed"], [])

    def test_cli_reads_observation_file_and_rejects_bad_json(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "observation.json"
            path.write_text(json.dumps({"service": "orders", "restart_count": 0,
                                        "cpu_percent": 95, "memory_percent": 30}), encoding="utf-8")
            command = [sys.executable, "-m", "resilience_lab.cli", "--file", str(path)]
            result = subprocess.run(command, capture_output=True, text=True, check=True)
            report = json.loads(result.stdout)
            self.assertEqual(report["observation"]["service"], "orders")
            self.assertEqual(report["actions_executed"], [])
            path.write_text("{", encoding="utf-8")
            result = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(result.returncode, 2)
            self.assertNotIn("Traceback", result.stderr)

    def test_format_report_healthy_and_anomalous(self):
        healthy_report = run_scenario("healthy")
        healthy_text = format_report(healthy_report)
        self.assertEqual(healthy_text, format_report(healthy_report))
        self.assertEqual(
            healthy_text,
            "\n".join([
                "Mode: simulation",
                "Scenario: healthy",
                "Service: checkout",
                "Observation: restarts=0, cpu=30%, memory=45%",
                "Hypothesis: no anomaly detected",
                "Evidence: none",
                "Recommendation (advisory): continue monitoring",
                "Actions executed: none",
            ]),
        )

        file_report = build_report(Observation("orders", 3, 20, 95))
        file_text = format_report(file_report)
        self.assertEqual(
            file_text,
            "\n".join([
                "Mode: simulation",
                "Scenario: none",
                "Service: orders",
                "Observation: restarts=3, cpu=20%, memory=95%",
                "Hypothesis: high memory usage",
                "Evidence: memory at or above 90%",
                "Recommendation (advisory): investigate memory usage",
                "Actions executed: none",
            ]),
        )

    def test_cli_text_format_for_scenario_and_file(self):
        examples = Path(__file__).resolve().parents[1] / "examples"
        cases = [
            (
                ["--scenario", "healthy", "--format", "text"],
                [
                    "Scenario: healthy",
                    "Service: checkout",
                    "Observation: restarts=0, cpu=30%, memory=45%",
                    "Hypothesis: no anomaly detected",
                    "Evidence: none",
                    "Recommendation (advisory): continue monitoring",
                    "Actions executed: none",
                ],
            ),
            (
                ["--scenario", "high-cpu", "--format", "text"],
                [
                    "Scenario: high-cpu",
                    "Service: checkout",
                    "Observation: restarts=0, cpu=95%, memory=45%",
                    "Hypothesis: high CPU usage",
                    "Evidence: CPU at or above 90%",
                    "Recommendation (advisory): investigate CPU usage",
                    "Actions executed: none",
                ],
            ),
            (
                ["--file", str(examples / "healthy.json"), "--format", "text"],
                [
                    "Scenario: none",
                    "Service: checkout",
                    "Observation: restarts=0, cpu=30%, memory=40%",
                    "Hypothesis: no anomaly detected",
                    "Evidence: none",
                    "Recommendation (advisory): continue monitoring",
                    "Actions executed: none",
                ],
            ),
            (
                ["--file", str(examples / "high-cpu.json"), "--format", "text"],
                [
                    "Scenario: none",
                    "Service: checkout",
                    "Observation: restarts=0, cpu=95%, memory=40%",
                    "Hypothesis: high CPU usage",
                    "Evidence: CPU at or above 90%",
                    "Recommendation (advisory): investigate CPU usage",
                    "Actions executed: none",
                ],
            ),
        ]
        for args, expected_lines in cases:
            with self.subTest(args=args):
                result = subprocess.run(
                    [sys.executable, "-m", "resilience_lab.cli", *args],
                    capture_output=True, text=True, check=True,
                )
                lines = result.stdout.splitlines()
                for line in expected_lines:
                    self.assertIn(line, lines)

    def test_cli_json_format_matches_default(self):
        default = subprocess.run(
            [sys.executable, "-m", "resilience_lab.cli", "--scenario", "high-cpu"],
            capture_output=True, text=True, check=True,
        )
        explicit = subprocess.run(
            [sys.executable, "-m", "resilience_lab.cli", "--scenario", "high-cpu", "--format", "json"],
            capture_output=True, text=True, check=True,
        )
        self.assertEqual(default.stdout, explicit.stdout)

    def test_cli_rejects_unknown_format(self):
        result = subprocess.run(
            [sys.executable, "-m", "resilience_lab.cli", "--scenario", "healthy", "--format", "xml"],
            capture_output=True, text=True,
        )
        self.assertNotEqual(result.returncode, 0)

    def test_format_report_escapes_control_characters_in_service(self):
        for raw, escaped in [
            ("checkout\nHypothesis: forged", r"checkout\nHypothesis: forged"),
            ("checkout\r\n\t\x1b[31mred\u2028line\u202e\\end", r"checkout\r\n\t\x1b[31mred\u2028line\u202e\\end"),
        ]:
            with self.subTest(raw=raw):
                report = build_report(Observation(raw, 0, 30, 45))
                text = format_report(report)
                lines = text.splitlines()
                self.assertEqual(len(lines), 8)
                self.assertEqual(lines[2], f"Service: {escaped}")
                self.assertEqual(lines[4], "Hypothesis: no anomaly detected")

    def test_cli_service_newline_escaped_in_text_but_preserved_in_json(self):
        service = "checkout\nHypothesis: forged"
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "observation.json"
            path.write_text(
                json.dumps({"service": service, "restart_count": 0, "cpu_percent": 30, "memory_percent": 45}),
                encoding="utf-8",
            )
            text_result = subprocess.run(
                [sys.executable, "-m", "resilience_lab.cli", "--file", str(path), "--format", "text"],
                capture_output=True, text=True, check=True,
            )
            lines = text_result.stdout.splitlines()
            self.assertEqual(len(lines), 8)
            self.assertEqual(lines[2], r"Service: checkout\nHypothesis: forged")
            self.assertEqual(lines[4], "Hypothesis: no anomaly detected")

            json_result = subprocess.run(
                [sys.executable, "-m", "resilience_lab.cli", "--file", str(path)],
                capture_output=True, text=True, check=True,
            )
            self.assertEqual(json.loads(json_result.stdout)["observation"]["service"], service)


if __name__ == "__main__":
    unittest.main()
