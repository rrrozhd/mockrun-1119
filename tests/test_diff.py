import os
import tempfile
import unittest

from mdtable.cli import unified_diff

from .test_cli import MESSY, TIDY, run

MESSY_DIFF = (
    b"@@ -1,7 +1,7 @@\n"
    b" # Title\n"
    b" \n"
    b"-|a|b|\n"
    b"-|-|-:|\n"
    b"-|long cell|1|\n"
    b"+| a         |    b |\n"
    b"+| --------- | ---: |\n"
    b"+| long cell |    1 |\n"
    b" \n"
    b" after\n"
)


class DiffOptionTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = directory.name

    def path(self, name):
        return os.path.join(self.directory, name)

    def write(self, name, data):
        with open(self.path(name), "wb") as handle:
            handle.write(data)
        return self.path(name)

    def read(self, name):
        with open(self.path(name), "rb") as handle:
            return handle.read()

    def header(self, path):
        name = path.encode()
        return b"--- " + name + b"\n+++ " + name + b"\n"

    def test_diff_of_an_unformatted_file(self):
        messy = self.write("messy.md", MESSY)
        result = run("--check", "--diff", messy)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, self.header(messy) + MESSY_DIFF)
        self.assertIn(b"messy.md is not formatted", result.stderr)
        self.assertEqual(self.read("messy.md"), MESSY)

    def test_formatted_file_prints_nothing(self):
        result = run("--check", "--diff", self.write("tidy.md", TIDY))
        self.assertEqual((result.returncode, result.stdout), (0, b""))

    def test_stdin_is_named_stdin(self):
        result = run("--diff", "--check", stdin=MESSY)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, self.header("stdin") + MESSY_DIFF)

    def test_several_files_get_one_diff_each(self):
        one = self.write("one.md", MESSY)
        tidy = self.write("tidy.md", TIDY)
        two = self.write("two.md", MESSY)
        result = run("--check", "--diff", one, tidy, two)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(
            result.stdout,
            self.header(one) + MESSY_DIFF + self.header(two) + MESSY_DIFF,
        )
        for name, data in (("one.md", MESSY), ("tidy.md", TIDY), ("two.md", MESSY)):
            self.assertEqual(self.read(name), data)
        self.assertEqual(sorted(os.listdir(self.directory)), ["one.md", "tidy.md", "two.md"])

    def test_error_still_exits_2_and_other_files_are_diffed(self):
        messy = self.write("messy.md", MESSY)
        long_row = self.write("long.md", b"|a|\n|-|\n|1|2|\n")
        result = run("--check", "--diff", long_row, self.path("absent.md"), messy)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, self.header(messy) + MESSY_DIFF)
        self.assertIn(b"long.md: line 3", result.stderr)

    def test_diff_without_check_is_a_usage_error(self):
        messy = self.write("messy.md", MESSY)
        for arguments in (["--diff", messy], ["--diff", "--write", messy], ["--diff"]):
            with self.subTest(arguments=arguments):
                result = run(*arguments, stdin=MESSY)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, b"")
                self.assertIn(b"--diff needs --check", result.stderr)
        self.assertEqual(self.read("messy.md"), MESSY)

    def test_help_mentions_diff(self):
        self.assertIn(b"--diff", run("--help").stdout)

    def test_diff_reflects_align(self):
        tidy = self.write("tidy.md", TIDY)
        result = run("--check", "--diff", "--align", "right", tidy)
        self.assertEqual(result.returncode, 1)
        self.assertIn(b"-| a         |    b |\n", result.stdout)
        self.assertIn(b"+|         a |    b |\n", result.stdout)
        self.assertIn(b"+| --------: | ---: |\n", result.stdout)

    def test_diff_reflects_max_width(self):
        tidy = self.write("tidy.md", TIDY)
        result = run("--check", "--diff", "--max-width", "5", tidy)
        self.assertEqual(result.returncode, 1)
        self.assertIn(b"-| long cell |    1 |\n", result.stdout)
        self.assertIn("+| long… |    1 |\n".encode(), result.stdout)

    def test_crlf_and_missing_final_newline(self):
        messy = b"intro\r\n\r\n|a|b|\r\n|-|-|\r\n|1|2|"
        result = run("--check", "--diff", stdin=messy)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(
            result.stdout,
            b"--- stdin\n+++ stdin\n"
            b"@@ -1,5 +1,5 @@\n"
            b" intro\r\n"
            b" \r\n"
            b"-|a|b|\r\n"
            b"-|-|-|\r\n"
            b"-|1|2|\n"
            b"\\ No newline at end of file\n"
            b"+| a   | b   |\r\n"
            b"+| --- | --- |\r\n"
            b"+| 1   | 2   |\n"
            b"\\ No newline at end of file\n",
        )

    def test_unchanged_last_line_without_newline(self):
        text = "|a|\n|-|\n\ntail"
        self.assertEqual(
            unified_diff(text, "| a   |\n| --- |\n\ntail", "x.md"),
            "--- x.md\n+++ x.md\n@@ -1,4 +1,4 @@\n"
            "-|a|\n-|-|\n+| a   |\n+| --- |\n \n tail\n"
            "\\ No newline at end of file\n",
        )

    def test_other_line_separators_do_not_split_a_line(self):
        # Form feed and U+2028 are not line ends in Markdown or to patch.
        text = "one\x0c two\n|a|\n|-|\n"
        diff = unified_diff(text, "one\x0c two\n| a   |\n| --- |\n", "x.md")
        self.assertIn(" one\x0c two\n", diff)
        self.assertEqual(diff.count("\n"), 8)

    def test_equal_texts_give_an_empty_diff(self):
        self.assertEqual(unified_diff("a\n", "a\n", "x.md"), "")


if __name__ == "__main__":
    unittest.main()
