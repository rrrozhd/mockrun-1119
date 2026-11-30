import os
import tempfile
import unittest

from .test_cli import MESSY, TIDY, run


class QuietOptionTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = directory.name

    def write(self, name, data):
        path = os.path.join(self.directory, name)
        with open(path, "wb") as handle:
            handle.write(data)
        return path

    def outcome(self, result):
        return (result.returncode, result.stdout, result.stderr)

    def test_unformatted_file_prints_nothing_and_exits_1(self):
        messy = self.write("messy.md", MESSY)
        result = run("--check", "--quiet", messy)
        self.assertEqual(self.outcome(result), (1, b"", b""))
        with open(messy, "rb") as handle:
            self.assertEqual(handle.read(), MESSY)

    def test_formatted_file_prints_nothing_and_exits_0(self):
        result = run("--check", "--quiet", self.write("tidy.md", TIDY))
        self.assertEqual(self.outcome(result), (0, b"", b""))

    def test_stdin(self):
        self.assertEqual(
            self.outcome(run("--quiet", "--check", stdin=MESSY)), (1, b"", b"")
        )
        self.assertEqual(
            self.outcome(run("--quiet", "--check", stdin=TIDY)), (0, b"", b"")
        )

    def test_several_files(self):
        result = run(
            "--check",
            "--quiet",
            self.write("tidy.md", TIDY),
            self.write("messy.md", MESSY),
        )
        self.assertEqual(self.outcome(result), (1, b"", b""))

    def test_other_options_still_decide_the_result(self):
        result = run("--check", "--quiet", "--compact", stdin=TIDY)
        self.assertEqual(self.outcome(result), (1, b"", b""))

    def test_check_without_quiet_still_reports(self):
        result = run("--check", self.write("messy.md", MESSY))
        self.assertEqual((result.returncode, result.stdout), (1, b""))
        self.assertIn(b"messy.md is not formatted", result.stderr)

    def test_errors_are_still_reported(self):
        result = run("--check", "--quiet", os.path.join(self.directory, "none.md"))
        self.assertEqual((result.returncode, result.stdout), (2, b""))
        self.assertIn(b"none.md", result.stderr)

    def test_quiet_needs_check(self):
        for arguments in (["--quiet"], ["--quiet", "--write", "x.md"]):
            with self.subTest(arguments=arguments):
                result = run(*arguments, stdin=TIDY)
                self.assertEqual((result.returncode, result.stdout), (2, b""))
                self.assertIn(b"--quiet needs --check", result.stderr)

    def test_quiet_and_diff_are_refused(self):
        result = run("--check", "--quiet", "--diff", stdin=MESSY)
        self.assertEqual((result.returncode, result.stdout), (2, b""))
        self.assertIn(b"--quiet cannot be combined with --diff", result.stderr)

    def test_quiet_and_stats_are_refused(self):
        result = run("--check", "--quiet", "--stats", stdin=MESSY)
        self.assertEqual((result.returncode, result.stdout), (2, b""))
        self.assertIn(b"--quiet cannot be combined with --stats", result.stderr)


if __name__ == "__main__":
    unittest.main()
