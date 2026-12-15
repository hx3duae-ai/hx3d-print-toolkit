import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from hx3d_print_toolkit.__main__ import main


class TestCommandLineInterface(unittest.TestCase):
    def test_missing_input_returns_structured_error(self):
        with tempfile.TemporaryDirectory() as directory:
            missing = Path(directory) / "missing.3mf"
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                result = main(["preview-3mf", str(missing)])
        self.assertEqual(result, 2)
        self.assertIn('"error"', stderr.getvalue())

    def test_help_exits_successfully(self):
        with self.assertRaises(SystemExit) as raised:
            main(["--help"])
        self.assertEqual(raised.exception.code, 0)


if __name__ == "__main__":
    unittest.main()
