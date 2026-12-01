import os
import tempfile
import unittest

from mdtable.cli import format_text

from .test_cli import run

TABLE = ["|Item NAME|Unit-Price|", "|---|--:|", "|fig Tree|0.40|", "|APPLE|1.20|"]
TEXT = "\n".join(TABLE) + "\n"
TWO_TABLES = "|ÉTÉ|N|\n|-|-|\n|A|1|\n\nText HERE\n\n  |EF|\n  |-|\n  |GH|\n"


class CommandLineLowerHeaderTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = directory.name

    def path(self, name, text):
        path = os.path.join(self.directory, name)
        with open(path, "wb") as handle:
            handle.write(text.encode("utf-8"))
        return path

    def test_header_is_lowercased_and_the_other_rows_kept(self):
        result = run("--lower-header", stdin=TEXT.encode())
        self.assertEqual(result.returncode, 0)
        self.assertEqual(
            result.stdout.decode(),
            "| item name | unit-price |\n"
            "| --------- | ---------: |\n"
            "| fig Tree  |       0.40 |\n"
            "| APPLE     |       1.20 |\n",
        )

    def test_every_table_and_the_text_between_is_kept(self):
        result = run("--lower-header", stdin=TWO_TABLES.encode())
        self.assertEqual(result.returncode, 0)
        self.assertEqual(
            result.stdout.decode(),
            "| été | n   |\n| --- | --- |\n| A   | 1   |\n\n"
            "Text HERE\n\n  | ef  |\n  | --- |\n  | GH  |\n",
        )

    def test_same_as_header_case_lower(self):
        short = run("--lower-header", stdin=TEXT.encode())
        long = run("--header-case", "lower", stdin=TEXT.encode())
        self.assertEqual(short.returncode, 0)
        self.assertEqual(short.stdout, long.stdout)

    def test_without_the_flag_the_output_is_unchanged(self):
        result = run(stdin=TEXT.encode())
        self.assertEqual(result.stdout.decode(), format_text(TEXT))
        self.assertEqual(
            result.stdout.decode().splitlines()[0], "| Item NAME | Unit-Price |"
        )

    def test_with_header_case_lower(self):
        result = run("--lower-header", "--header-case", "lower", stdin=TEXT.encode())
        self.assertEqual(result.returncode, 0)
        self.assertEqual(
            result.stdout.decode(), format_text(TEXT, header_case="lower")
        )

    def test_wins_over_another_header_case(self):
        for arguments in (
            ("--lower-header", "--header-case", "upper"),
            ("--header-case", "title", "--lower-header"),
        ):
            with self.subTest(arguments=arguments):
                result = run(*arguments, stdin=TEXT.encode())
                self.assertEqual(result.returncode, 0)
                self.assertEqual(
                    result.stdout.decode(), format_text(TEXT, header_case="lower")
                )

    def test_not_with_upper_header(self):
        for arguments in (
            ("--lower-header", "--upper-header"),
            ("--upper-header", "--lower-header"),
        ):
            with self.subTest(arguments=arguments):
                result = run(*arguments, stdin=TEXT.encode())
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, b"")

    def test_takes_no_value(self):
        result = run("--lower-header=yes", stdin=TEXT.encode())
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, b"")

    def test_check(self):
        tidy = self.path("tidy.md", format_text(TEXT))
        self.assertEqual(run("--check", "--lower-header", tidy).returncode, 1)
        lower = self.path("lower.md", format_text(TEXT, header_case="lower"))
        self.assertEqual(run("--check", "--lower-header", lower).returncode, 0)

    def test_write(self):
        path = self.path("notes.md", TEXT)
        result = run("--write", "--lower-header", path)
        self.assertEqual(result.returncode, 0)
        with open(path, encoding="utf-8", newline="") as handle:
            self.assertEqual(handle.read(), format_text(TEXT, header_case="lower"))

    def test_with_tabs(self):
        result = run("--tabs", "--lower-header", stdin=b"ITEM\tQty\nFIG\t2\n")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(
            result.stdout.decode().splitlines(),
            ["| item | qty |", "| ---- | --- |", "| FIG  | 2   |"],
        )


if __name__ == "__main__":
    unittest.main()
