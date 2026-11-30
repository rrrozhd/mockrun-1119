import os
import tempfile
import unittest

from mdtable.cli import format_text
from mdtable.format import display_width, format_table

from .test_cli import run

TABLE = ["|Item|Qty|", "|---|--:|", "|Watermelon|2|", "|Fig|12000|"]


def widths(row):
    """Display width of each cell of a formatted row, padding included."""
    return [display_width(cell) - 2 for cell in row[1:-1].split("|")]


class FormatTableMinWidthTest(unittest.TestCase):
    def test_narrow_columns_are_widened(self):
        self.assertEqual(
            format_table(list(TABLE), min_width=8),
            [
                "| Item       |      Qty |",
                "| ---------- | -------: |",
                "| Watermelon |        2 |",
                "| Fig        |    12000 |",
            ],
        )

    def test_every_row_has_every_column_at_least_that_wide(self):
        for limit in range(1, 16):
            rows = format_table(list(TABLE), min_width=limit)
            for row in rows:
                with self.subTest(limit=limit, row=row):
                    self.assertEqual(widths(row), [max(10, limit), max(5, limit)])

    def test_wider_columns_and_small_minimum_change_nothing(self):
        plain = format_table(list(TABLE))
        self.assertEqual(format_table(list(TABLE), min_width=None), plain)
        self.assertEqual(format_table(list(TABLE), min_width=1), plain)
        self.assertEqual(format_table(list(TABLE), min_width=5), plain)

    def test_padding_follows_alignment(self):
        self.assertEqual(
            format_table(
                ["|a|b|c|", "|---|---|---|", "|x|y|z|"],
                ["left", "right", "center"],
                min_width=6,
            ),
            [
                "| a      |      b |   c    |",
                "| :----- | -----: | :----: |",
                "| x      |      y |   z    |",
            ],
        )

    def test_wide_characters_are_measured_by_display_width(self):
        rows = format_table(["|東京|", "|---|", "|x|"], min_width=7)
        self.assertEqual(rows[0], "| 東京    |")
        self.assertEqual(rows[1], "| ------- |")

    def test_empty_body_and_empty_cells(self):
        self.assertEqual(
            format_table(["|a|b|", "|---|---|", "|x|"], min_width=5),
            ["| a     | b     |", "| ----- | ----- |", "| x     |       |"],
        )
        self.assertEqual(
            format_table(["|a|", "|---|"], min_width=5), ["| a     |", "| ----- |"]
        )

    def test_with_max_width(self):
        rows = format_table(list(TABLE), max_width=8, min_width=8)
        self.assertEqual(
            rows,
            [
                "| Item     |      Qty |",
                "| -------- | -------: |",
                "| Waterme… |        2 |",
                "| Fig      |    12000 |",
            ],
        )

    def test_min_width_above_max_width_is_refused(self):
        with self.assertRaisesRegex(ValueError, "min width 9 is greater than max width 8"):
            format_table(list(TABLE), max_width=8, min_width=9)

    def test_invalid_min_width_is_refused(self):
        for value in (0, -1, 2.5, "5", True):
            with self.subTest(value=value), self.assertRaises(ValueError):
                format_table(list(TABLE), min_width=value)


class FormatTextMinWidthTest(unittest.TestCase):
    def test_every_table_is_widened_and_the_rest_untouched(self):
        text = "intro\n\n|a|\n|-|\n|x|\n\ntext | here\n\n  |b|c|\n  |-|-|\n"
        self.assertEqual(
            format_text(text, min_width=5),
            "intro\n\n| a     |\n| ----- |\n| x     |\n\ntext | here\n\n"
            "  | b     | c     |\n  | ----- | ----- |\n",
        )

    def test_invalid_values_are_refused_even_without_tables(self):
        with self.assertRaises(ValueError):
            format_text("no tables\n", min_width=0)
        with self.assertRaises(ValueError):
            format_text("no tables\n", max_width=3, min_width=4)


class CliMinWidthTest(unittest.TestCase):
    MESSY = b"|a|b|\n|-|-:|\n|x|y|\n"
    TIDY = b"| a     |     b |\n| ----- | ----: |\n| x     |     y |\n"

    def test_stdin_to_stdout(self):
        result = run("--min-width", "5", stdin=self.MESSY)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, self.TIDY)

    def test_with_align(self):
        result = run("--min-width", "5", "--align", "center,left", stdin=self.MESSY)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            result.stdout, b"|   a   | b     |\n| :---: | :---- |\n|   x   | y     |\n"
        )

    def test_with_max_width(self):
        result = run(
            "--min-width", "5", "--max-width", "6", stdin=b"|a|b|\n|-|-|\n|x|long cell|\n"
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            result.stdout,
            "| a     | b     |\n| ----- | ----- |\n| x     | long… |\n".encode(),
        )

    def test_check(self):
        self.assertEqual(run("--check", "--min-width", "5", stdin=self.TIDY).returncode, 0)
        self.assertEqual(run("--check", "--min-width", "6", stdin=self.TIDY).returncode, 1)
        self.assertEqual(run("--check", "--min-width", "5", stdin=self.MESSY).returncode, 1)

    def test_write(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "notes.md")
            with open(path, "wb") as handle:
                handle.write(self.MESSY)
            result = run("--write", "--min-width", "5", path)
            self.assertEqual(result.returncode, 0, result.stderr)
            with open(path, "rb") as handle:
                self.assertEqual(handle.read(), self.TIDY)

    def test_invalid_value_is_a_usage_error(self):
        for value in ("0", "-3", "2.5", "wide", ""):
            with self.subTest(value=value):
                result = run(f"--min-width={value}", stdin=self.MESSY)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, b"")
                self.assertIn(b"--min-width", result.stderr)
                self.assertIn(b"positive whole number", result.stderr)

    def test_min_width_above_max_width_is_a_usage_error(self):
        result = run("--min-width", "9", "--max-width", "8", stdin=self.MESSY)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, b"")
        self.assertIn(b"--min-width 9 is greater than --max-width 8", result.stderr)
        equal = run("--min-width", "8", "--max-width", "8", stdin=self.MESSY)
        self.assertEqual(equal.returncode, 0, equal.stderr)


if __name__ == "__main__":
    unittest.main()
