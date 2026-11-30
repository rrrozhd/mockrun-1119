import os
import subprocess
import sys
import tempfile
import unittest

from mdtable.cli import set_line_endings

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

LF = b"# Title\n\n|a|b|\n|-|-:|\n|long cell|1|\n\nafter\n"
CRLF = LF.replace(b"\n", b"\r\n")
MIXED = b"# Title\r\n\n|a|b|\r\n|-|-:|\n|long cell|1|\r\n\nafter\n"
TIDY_LF = (
    b"# Title\n\n"
    b"| a         |    b |\n"
    b"| --------- | ---: |\n"
    b"| long cell |    1 |\n"
    b"\nafter\n"
)
TIDY_CRLF = TIDY_LF.replace(b"\n", b"\r\n")
TIDY_MIXED = (
    b"# Title\r\n\n"
    b"| a         |    b |\r\n"
    b"| --------- | ---: |\n"
    b"| long cell |    1 |\r\n"
    b"\nafter\n"
)


def run(*args, stdin=None):
    return subprocess.run(
        [sys.executable, "-m", "mdtable", *args],
        input=stdin,
        capture_output=True,
        cwd=ROOT,
    )


class SetLineEndingsTest(unittest.TestCase):
    def test_lf(self):
        self.assertEqual(set_line_endings("a\r\nb\nc\r\n", "lf"), "a\nb\nc\n")

    def test_crlf_does_not_double_carriage_returns(self):
        self.assertEqual(
            set_line_endings("a\r\nb\nc\r\n", "crlf"), "a\r\nb\r\nc\r\n"
        )

    def test_last_line_without_ending_stays_without(self):
        self.assertEqual(set_line_endings("a\nb", "crlf"), "a\r\nb")
        self.assertEqual(set_line_endings("a\r\nb", "lf"), "a\nb")

    def test_carriage_return_inside_a_line_is_kept(self):
        self.assertEqual(set_line_endings("a\rb\r\n", "lf"), "a\rb\n")
        self.assertEqual(set_line_endings("a\rb\n", "crlf"), "a\rb\r\n")

    def test_empty_text(self):
        self.assertEqual(set_line_endings("", "crlf"), "")


class EndOfLineOptionTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = directory.name

    def write(self, data):
        path = os.path.join(self.directory, "doc.md")
        with open(path, "wb") as handle:
            handle.write(data)
        return path

    def read(self, path):
        with open(path, "rb") as handle:
            return handle.read()

    def test_lf_output_from_any_input(self):
        for data in (LF, CRLF, MIXED):
            result = run("--end-of-line", "lf", stdin=data)
            self.assertEqual((result.stdout, result.returncode), (TIDY_LF, 0))

    def test_crlf_output_from_any_input(self):
        for data in (LF, CRLF, MIXED):
            result = run("--end-of-line", "crlf", stdin=data)
            self.assertEqual((result.stdout, result.returncode), (TIDY_CRLF, 0))
            self.assertNotIn(b"\r\r", result.stdout)

    def test_without_the_option_endings_are_kept(self):
        for data, tidy in ((LF, TIDY_LF), (CRLF, TIDY_CRLF), (MIXED, TIDY_MIXED)):
            self.assertEqual(run(stdin=data).stdout, tidy)

    def test_last_line_without_ending(self):
        result = run("--end-of-line", "crlf", stdin=LF[:-1])
        self.assertEqual(result.stdout, TIDY_CRLF[:-2])
        result = run("--end-of-line", "lf", stdin=CRLF[:-2])
        self.assertEqual(result.stdout, TIDY_LF[:-1])

    def test_file_argument(self):
        path = self.write(MIXED)
        self.assertEqual(run("--end-of-line", "crlf", path).stdout, TIDY_CRLF)
        self.assertEqual(self.read(path), MIXED)

    def test_write_changes_endings(self):
        path = self.write(TIDY_LF)
        result = run("--write", "--end-of-line", "crlf", path)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout, os.fsencode(path) + b"\n")
        self.assertEqual(self.read(path), TIDY_CRLF)

    def test_write_formats_and_changes_endings(self):
        path = self.write(MIXED)
        run("--write", "--end-of-line", "lf", path)
        self.assertEqual(self.read(path), TIDY_LF)

    def test_write_leaves_a_file_that_already_matches(self):
        path = self.write(TIDY_CRLF)
        result = run("--write", "--end-of-line", "crlf", path)
        self.assertEqual((result.stdout, result.returncode), (b"", 0))
        self.assertEqual(self.read(path), TIDY_CRLF)

    def test_check_compares_endings(self):
        path = self.write(TIDY_LF)
        self.assertEqual(run("--check", path).returncode, 0)
        self.assertEqual(run("--check", "--end-of-line", "lf", path).returncode, 0)
        result = run("--check", "--end-of-line", "crlf", path)
        self.assertEqual(result.returncode, 1)
        self.assertIn(b"is not formatted", result.stderr)
        self.assertEqual(self.read(path), TIDY_LF)

    def test_check_mixed_endings(self):
        path = self.write(TIDY_MIXED)
        self.assertEqual(run("--check", path).returncode, 0)
        for value in ("lf", "crlf"):
            self.assertEqual(
                run("--check", "--end-of-line", value, path).returncode, 1
            )

    def test_check_diff_shows_ending_changes(self):
        result = run("--check", "--diff", "--end-of-line", "crlf", stdin=b"a\nb\r\n")
        self.assertEqual(result.returncode, 1)
        self.assertIn(b"-a\n+a\r\n", result.stdout)

    def test_tabs(self):
        result = run("--tabs", "--end-of-line", "crlf", stdin=b"a\tb\n1\t2\n")
        self.assertEqual(
            result.stdout, b"| a   | b   |\r\n| --- | --- |\r\n| 1   | 2   |\r\n"
        )

    def test_invalid_value_is_wrong_usage(self):
        for value in ("cr", "LF", "", "auto"):
            result = run("--end-of-line", value, stdin=LF)
            self.assertEqual((result.stdout, result.returncode), (b"", 2))
            self.assertIn(b"--end-of-line", result.stderr)

    def test_value_is_required(self):
        self.assertEqual(run("--end-of-line", stdin=LF).returncode, 2)

    def test_help_mentions_the_option(self):
        self.assertIn(b"--end-of-line", run("--help").stdout)


if __name__ == "__main__":
    unittest.main()
