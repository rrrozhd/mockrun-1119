import unittest

from mdtable.cli import format_text
from mdtable.format import display_width, format_table, truncate

from .test_cli import run

TABLE = ["|Name|Note|", "|---|--:|", "|mdtable|lines up the columns|", "|ok|short|"]


class TruncateTest(unittest.TestCase):
    def test_cell_within_limit_is_unchanged(self):
        self.assertEqual(truncate("hello", 5), "hello")
        self.assertEqual(truncate("", 1), "")

    def test_long_cell_ends_with_ellipsis_and_fits(self):
        self.assertEqual(truncate("hello world", 8), "hello w\u2026")
        self.assertEqual(truncate("hello", 1), "\u2026")

    def test_space_before_the_ellipsis_is_dropped(self):
        self.assertEqual(truncate("hello world", 7), "hello\u2026")

    def test_wide_characters_count_two_columns(self):
        text = "\u6771\u4eac\u30bf\u30ef\u30fc"  # five wide characters
        for limit in range(1, 10):
            cut = truncate(text, limit)
            self.assertLessEqual(display_width(cut), limit)
            self.assertTrue(cut.endswith("\u2026"))
        self.assertEqual(truncate(text, 6), "\u6771\u4eac\u2026")
        self.assertEqual(truncate(text, 5), "\u6771\u4eac\u2026")
        self.assertEqual(truncate(text, 10), text)

    def test_combining_mark_stays_with_its_letter(self):
        self.assertEqual(truncate("ae\u0301bcd", 3), "ae\u0301\u2026")

    def test_escape_pair_is_not_split(self):
        self.assertEqual(truncate("ab\\|cd", 4), "ab\u2026")
        self.assertEqual(truncate("ab\\|cd", 5), "ab\\|\u2026")


class FormatTableMaxWidthTest(unittest.TestCase):
    def test_long_cells_are_cut_and_columns_shrink(self):
        self.assertEqual(
            format_table(list(TABLE), max_width=10),
            [
                "| Name    |      Note |",
                "| ------- | --------: |",
                "| mdtable | lines up\u2026 |",
                "| ok      |     short |",
            ],
        )

    def test_header_is_cut_too(self):
        rows = format_table(["|A long header|", "|---|", "|x|"], max_width=6)
        self.assertEqual(rows[0], "| A lon\u2026 |")

    def test_no_cell_exceeds_the_limit(self):
        for limit in range(1, 25):
            rows = format_table(list(TABLE), max_width=limit)
            for row in (rows[0], *rows[2:]):
                for cell in row.strip("|").split("|"):
                    self.assertLessEqual(display_width(cell.strip()), limit)

    def test_default_and_large_limit_change_nothing(self):
        plain = format_table(list(TABLE))
        self.assertEqual(format_table(list(TABLE), max_width=None), plain)
        self.assertEqual(format_table(list(TABLE), max_width=20), plain)
        self.assertNotIn("\u2026", "".join(plain))

    def test_invalid_values_are_rejected(self):
        for value in (0, -3, 2.5, "10", True):
            with self.assertRaises(ValueError) as caught:
                format_table(list(TABLE), max_width=value)
            self.assertIn("positive integer", str(caught.exception))


class FormatTextMaxWidthTest(unittest.TestCase):
    def test_only_tables_are_cut(self):
        text = "a long line of prose stays\n\n|a|\n|-|\n|a long cell|\n"
        self.assertEqual(
            format_text(text, max_width=6),
            "a long line of prose stays\n\n| a      |\n| ------ |\n| a lon\u2026 |\n",
        )

    def test_invalid_value_is_rejected_even_without_tables(self):
        with self.assertRaises(ValueError):
            format_text("no tables\n", max_width=0)


class CommandLineMaxWidthTest(unittest.TestCase):
    MESSY = b"|a|\n|-|\n|a long cell|\n"

    def test_flag_cuts_cells(self):
        result = run("--max-width", "6", stdin=self.MESSY)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(
            result.stdout.decode("utf-8"),
            "| a      |\n| ------ |\n| a lon\u2026 |\n",
        )

    def test_without_flag_nothing_is_cut(self):
        result = run(stdin=self.MESSY)
        self.assertEqual(
            result.stdout, b"| a           |\n| ----------- |\n| a long cell |\n"
        )

    def test_check_uses_the_limit(self):
        tidy = b"| a           |\n| ----------- |\n| a long cell |\n"
        self.assertEqual(run("--check", stdin=tidy).returncode, 0)
        self.assertEqual(run("--check", "--max-width", "6", stdin=tidy).returncode, 1)

    def test_invalid_values_are_usage_errors(self):
        for value in ("0", "-1", "abc", "2.5", ""):
            result = run("--max-width", value, stdin=self.MESSY)
            self.assertEqual(result.returncode, 2, value)
            self.assertEqual(result.stdout, b"")
            self.assertIn(b"--max-width", result.stderr)
            self.assertIn(b"positive whole number", result.stderr)


if __name__ == "__main__":
    unittest.main()
