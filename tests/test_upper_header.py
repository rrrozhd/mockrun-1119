import os
import tempfile
import unittest

from mdtable.cli import format_text

from .test_cli import run

TABLE = ["|item NAME|unit-price|", "|---|--:|", "|fig Tree|0.40|", "|APPLE|1.20|"]
TEXT = "\n".join(TABLE) + "\n"
TWO_TABLES = "|straße|n|\n|-|-|\n|a|1|\n\ntext here\n\n  |ef|\n  |-|\n  |gh|\n"


class CommandLineUpperHeaderTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = directory.name

    def path(self, name, text):
        path = os.path.join(self.directory, name)
        with open(path, "wb") as handle:
            handle.write(text.encode("utf-8"))
        return path

    def test_header_is_uppercased_and_the_other_rows_kept(self):
        result = run("--upper-header", stdin=TEXT.encode())
        self.assertEqual(result.returncode, 0)
        self.assertEqual(
            result.stdout.decode(),
            "| ITEM NAME | UNIT-PRICE |\n"
            "| --------- | ---------: |\n"
            "| fig Tree  |       0.40 |\n"
            "| APPLE     |       1.20 |\n",
        )

    def test_every_table_and_widths_follow_the_header(self):
        result = run("--upper-header", stdin=TWO_TABLES.encode())
        self.assertEqual(result.returncode, 0)
        self.assertEqual(
            result.stdout.decode(),
            "| STRASSE | N   |\n| ------- | --- |\n| a       | 1   |\n\n"
            "text here\n\n  | EF  |\n  | --- |\n  | gh  |\n",
        )

    def test_same_as_header_case_upper(self):
        short = run("--upper-header", stdin=TEXT.encode())
        long = run("--header-case", "upper", stdin=TEXT.encode())
        self.assertEqual(short.stdout, long.stdout)

    def test_without_the_flag_the_output_is_unchanged(self):
        result = run(stdin=TEXT.encode())
        self.assertEqual(result.stdout.decode(), format_text(TEXT))
        self.assertEqual(
            result.stdout.decode().splitlines()[0], "| item NAME | unit-price |"
        )

    def test_with_header_case_upper(self):
        result = run("--upper-header", "--header-case", "upper", stdin=TEXT.encode())
        self.assertEqual(result.returncode, 0)
        self.assertEqual(
            result.stdout.decode(), format_text(TEXT, header_case="upper")
        )

    def test_wins_over_another_header_case(self):
        for arguments in (
            ("--upper-header", "--header-case", "lower"),
            ("--header-case", "title", "--upper-header"),
        ):
            with self.subTest(arguments=arguments):
                result = run(*arguments, stdin=TEXT.encode())
                self.assertEqual(result.returncode, 0)
                self.assertEqual(
                    result.stdout.decode(), format_text(TEXT, header_case="upper")
                )

    def test_takes_no_value(self):
        result = run("--upper-header=yes", stdin=TEXT.encode())
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, b"")

    def test_check(self):
        tidy = self.path("tidy.md", format_text(TEXT))
        self.assertEqual(run("--check", "--upper-header", tidy).returncode, 1)
        upper = self.path("upper.md", format_text(TEXT, header_case="upper"))
        self.assertEqual(run("--check", "--upper-header", upper).returncode, 0)

    def test_write(self):
        path = self.path("notes.md", TEXT)
        result = run("--write", "--upper-header", path)
        self.assertEqual(result.returncode, 0)
        with open(path, encoding="utf-8", newline="") as handle:
            self.assertEqual(handle.read(), format_text(TEXT, header_case="upper"))

    def test_with_tabs(self):
        result = run("--tabs", "--upper-header", stdin=b"item\tqty\nfig\t2\n")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(
            result.stdout.decode().splitlines()[0], "| ITEM | QTY |"
        )


if __name__ == "__main__":
    unittest.main()
