import errno
import os
import subprocess
import sys
import tempfile
import unittest
from io import StringIO
from itertools import combinations
from pathlib import Path
from unittest.mock import patch

from resilience_lab import cli


FILE_INPUTS = {
    "--file": "examples/healthy.json",
    "--exercise": "examples/recovery-exercise.json",
    "--evaluate": "examples/evaluation.json",
}
INPUTS = {**FILE_INPUTS, "--scenario": "healthy"}


class CliErrorTests(unittest.TestCase):
    def assert_cli_error(self, args, *expected, exit_code=2):
        result = subprocess.run(
            [sys.executable, "-m", "resilience_lab.cli", *args],
            capture_output=True, text=True,
        )
        if exit_code is None:
            self.assertNotEqual(result.returncode, 0, result.stderr)
        else:
            self.assertEqual(result.returncode, exit_code, result.stderr)
        self.assertEqual(result.stdout, "")
        self.assertNotIn("Traceback", result.stderr)
        self.assertIn("error:", result.stderr)
        # argparse lists every option in the usage text before the error.
        message = result.stderr.partition("error:")[2]
        self.assertTrue(message.strip(), result.stderr)
        for fragment in expected:
            self.assertIn(fragment, message)

    def assert_file_error(self, path, *expected, exit_code=2):
        for option in FILE_INPUTS:
            with self.subTest(option=option):
                self.assert_cli_error([option, str(path)], *expected, exit_code=exit_code)

    def test_missing_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "missing.json"
            self.assert_file_error(path, path.name, os.strerror(errno.ENOENT))

    def test_invalid_json(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "invalid.json"
            path.write_text('{"service": }', encoding="utf-8")
            self.assert_file_error(path, "Expecting value", "line 1")

    def test_excessive_json_nesting(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "deep.json"
            path.write_text("[" * 50_000, encoding="utf-8")
            # The decoder may report malformed JSON or hit its recursion limit.
            self.assert_file_error(path, exit_code=None)

    def test_json_decoder_recursion_error(self):
        path = Path(__file__).resolve().parents[1] / FILE_INPUTS["--file"]
        with (
            patch.object(sys, "argv", ["resilience-lab", "--file", str(path)]),
            patch.object(cli.json, "loads", side_effect=RecursionError),
            patch.object(sys, "stdout", new_callable=StringIO) as stdout,
            patch.object(sys, "stderr", new_callable=StringIO) as stderr,
            self.assertRaises(SystemExit) as raised,
        ):
            cli.main()
        self.assertEqual(raised.exception.code, 2)
        self.assertEqual(stdout.getvalue(), "")
        self.assertIn("error: JSON is nested too deeply", stderr.getvalue())
        self.assertNotIn("Traceback", stderr.getvalue())

    def test_invalid_utf8(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "invalid.json"
            path.write_bytes(b'{"service": "\xff"}')
            self.assert_file_error(path, "utf-8", "decode")

    def test_missing_input_option(self):
        self.assert_cli_error([], "required", *INPUTS)

    def test_missing_option_value(self):
        for option in INPUTS:
            with self.subTest(option=option):
                self.assert_cli_error([option], option, "expected one argument")

    def test_conflicting_options(self):
        for first, second in combinations(INPUTS, 2):
            with self.subTest(first=first, second=second):
                args = [first, INPUTS[first], second, INPUTS[second]]
                self.assert_cli_error(args, first, second, "not allowed")

    def test_text_format_rejected_for_unsupported_modes(self):
        for option in ("--exercise", "--evaluate"):
            with self.subTest(option=option):
                self.assert_cli_error(
                    [option, FILE_INPUTS[option], "--format", "text"],
                    "--format text",
                )


if __name__ == "__main__":
    unittest.main()
