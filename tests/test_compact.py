import os
import tempfile
import unittest

from mdtable.cli import format_text
from mdtable.format import format_table

from .test_cli import run

TABLE = ["| Item | Qty | Note | Id |", "|---|--:|:-:|:--|", "| Watermelon | 2 | ok | 1 |"]


class FormatTableCompactTest(unittest.TestCase):
    def test_cells_are_not_padded(self):
        self.assertEqual(
            format_table(list(TABLE), compact=True),
            [
                "| Item | Qty | Note | Id |",
                "| --- | --: | :-: | :-- |",
                "| Watermelon | 2 | ok | 1 |",
            ],
        )

    def test_padded_table_loses_its_padding(self):
        padded = format_table(list(TABLE))
        self.assertEqual(
            format_table(padded, compact=True), format_table(list(TABLE), compact=True)
        )

    def test_without_compact_output_is_unchanged(self):
        self.assertEqual(
            format_table(list(TABLE), compact=False), format_table(list(TABLE))
        )
        self.assertEqual(
            format_table(["|a|bb|", "|-|:-:|", "|1|2|"]),
            ["| a   |  bb   |", "| --- | :---: |", "| 1   |   2   |"],
        )

    def test_short_row_gains_empty_cells(self):
        self.assertEqual(
            format_table(["|a|b|c|", "|-|-|-|", "|x|"], compact=True),
            ["| a | b | c |", "| --- | --- | --- |", "| x |  |  |"],
        )

    def test_table_without_body(self):
        self.assertEqual(
            format_table(["|a|b|", "|-|-:|"], compact=True),
            ["| a | b |", "| --- | --: |"],
        )

    def test_wide_characters(self):
        self.assertEqual(
            format_table(["|東京|b|", "|-|-|", "|x|y|"], compact=True),
            ["| 東京 | b |", "| --- | --- |", "| x | y |"],
        )

    def test_with_align(self):
        self.assertEqual(
            format_table(
                ["|a|b|c|", "|-|-|-|", "|1|2|3|"],
                ["right", "center", "left"],
                compact=True,
            ),
            ["| a | b | c |", "| --: | :-: | :-- |", "| 1 | 2 | 3 |"],
        )

    def test_with_max_width(self):
        self.assertEqual(
            format_table(["|name|n|", "|-|-|", "|bravo|1|"], max_width=3, compact=True),
            ["| na… | n |", "| --- | --- |", "| br… | 1 |"],
        )

    def test_with_sort(self):
        self.assertEqual(
            format_table(["|a|b|", "|-|-|", "|y|10|", "|x|9|"], sort=2, compact=True),
            ["| a | b |", "| --- | --- |", "| x | 9 |", "| y | 10 |"],
        )

    def test_with_min_width_is_refused(self):
        with self.assertRaisesRegex(ValueError, "compact cannot be combined"):
            format_table(list(TABLE), min_width=5, compact=True)

    def test_compacting_twice_changes_nothing(self):
        once = format_table(list(TABLE), compact=True)
        self.assertEqual(format_table(list(once), compact=True), once)


class FormatTextCompactTest(unittest.TestCase):
    def test_every_table_is_compact_and_the_rest_untouched(self):
        text = "# T\r\n\r\n- item\r\n  | a   |  bb   |\r\n  | --- | :---: |\r\n  | 1   |   2   |\r\n\r\nend  |"
        self.assertEqual(
            format_text(text, compact=True),
            "# T\r\n\r\n- item\r\n  | a | bb |\r\n  | --- | :-: |\r\n  | 1 | 2 |\r\n\r\nend  |",
        )

    def test_with_min_width_is_refused(self):
        with self.assertRaises(ValueError):
            format_text("no tables\n", min_width=4, compact=True)


class CommandLineCompactTest(unittest.TestCase):
    MESSY = b"|a|bb|\n|-|:-:|\n|y|10|\n|x|9|\n"
    COMPACT = b"| a | bb |\n| --- | :-: |\n| y | 10 |\n| x | 9 |\n"
    PADDED = b"| a   |  bb   |\n| --- | :---: |\n| y   |  10   |\n| x   |   9   |\n"

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = os.path.join(directory.name, "notes.md")

    def write(self, data):
        with open(self.path, "wb") as handle:
            handle.write(data)

    def test_stdin_to_stdout(self):
        result = run("--compact", stdin=self.MESSY)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout, self.COMPACT)
        self.assertEqual(run("--compact", stdin=self.PADDED).stdout, self.COMPACT)

    def test_without_the_flag_output_is_padded(self):
        self.assertEqual(run(stdin=self.MESSY).stdout, self.PADDED)

    def test_with_min_width_is_a_usage_error(self):
        for arguments in (("--compact", "--min-width", "5"), ("--min-width=1", "--compact")):
            with self.subTest(arguments=arguments):
                result = run(*arguments, stdin=self.MESSY)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, b"")
                self.assertIn(
                    b"--compact cannot be combined with --min-width", result.stderr
                )

    def test_with_sort(self):
        result = run("--compact", "--sort", "2", stdin=self.MESSY)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(
            result.stdout, b"| a | bb |\n| --- | :-: |\n| x | 9 |\n| y | 10 |\n"
        )

    def test_with_align_and_max_width(self):
        result = run(
            "--compact", "--align", "right", "--max-width", "3",
            stdin=b"|name|n|\n|-|-|\n|bravo|1|\n",
        )
        self.assertEqual(result.returncode, 0)
        self.assertEqual(
            result.stdout.decode(), "| na… | n |\n| --: | --- |\n| br… | 1 |\n"
        )

    def test_check_takes_compact_as_formatted(self):
        self.write(self.COMPACT)
        self.assertEqual(run("--check", "--compact", self.path).returncode, 0)
        self.assertEqual(run("--check", self.path).returncode, 1)
        self.write(self.PADDED)
        result = run("--check", "--compact", self.path)
        self.assertEqual(result.returncode, 1)
        self.assertIn(b"is not formatted", result.stderr)

    def test_check_diff(self):
        self.write(self.PADDED)
        result = run("--check", "--diff", "--compact", self.path)
        self.assertEqual(result.returncode, 1)
        diff = result.stdout.decode()
        self.assertIn("-| a   |  bb   |\n", diff)
        self.assertIn("-| --- | :---: |\n", diff)
        self.assertIn("+| a | bb |\n", diff)
        self.assertIn("+| x | 9 |\n", diff)
        self.assertIn("+| --- | :-: |\n", diff)
        self.write(self.COMPACT)
        result = run("--check", "--diff", "--compact", self.path)
        self.assertEqual((result.returncode, result.stdout), (0, b""))

    def test_write(self):
        self.write(self.PADDED)
        result = run("--write", "--compact", self.path)
        self.assertEqual(result.returncode, 0)
        with open(self.path, "rb") as handle:
            self.assertEqual(handle.read(), self.COMPACT)
        self.assertEqual(run("--write", "--compact", self.path).stdout, b"")
