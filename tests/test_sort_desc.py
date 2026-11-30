import os
import re
import tempfile
import unittest

from mdtable.cli import format_text
from mdtable.format import check_sort_desc, format_table
from mdtable.tsv import tsv_to_table

from .test_cli import run
from .test_readme import read_readme

TABLE = [
    "| Item | Qty |",
    "|---|--:|",
    "| Watermelon | 2 |",
    "| Fig | 12000 |",
    "| Apple | 14 |",
]
BY_QTY = [
    "| Item       |   Qty |",
    "| ---------- | ----: |",
    "| Fig        | 12000 |",
    "| Apple      |    14 |",
    "| Watermelon |     2 |",
]
BY_ITEM = [
    "| Item       |   Qty |",
    "| ---------- | ----: |",
    "| Watermelon |     2 |",
    "| Fig        | 12000 |",
    "| Apple      |    14 |",
]
TEXT = "# Stock\n\n" + "\n".join(TABLE) + "\n\nafter\n"
SORTED_TEXT = "# Stock\n\n" + "\n".join(BY_QTY) + "\n\nafter\n"


class CheckSortDescTest(unittest.TestCase):
    def test_none_and_positive_integers_pass(self):
        check_sort_desc(None)
        check_sort_desc(None, 2, True)
        check_sort_desc(1)
        check_sort_desc(40)

    def test_anything_else_is_refused(self):
        for value in (0, -1, 2.5, "3", True):
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValueError, "sort desc column"):
                    check_sort_desc(value)

    def test_sort_or_reverse_with_it_is_refused(self):
        with self.assertRaisesRegex(ValueError, "combined with sort"):
            check_sort_desc(1, 2)
        with self.assertRaisesRegex(ValueError, "combined with reverse"):
            check_sort_desc(1, None, True)


class FormatTableSortDescTest(unittest.TestCase):
    def test_numbers_are_ordered_by_value_largest_first(self):
        self.assertEqual(format_table(list(TABLE), sort_desc=2), BY_QTY)

    def test_text_is_ordered_largest_first(self):
        self.assertEqual(format_table(list(TABLE), sort_desc=1), BY_ITEM)

    def test_header_and_alignment_row_stay_on_top(self):
        result = format_table(["|9|", "|-|", "|1|", "|20|"], sort_desc=1)
        self.assertEqual(
            result, ["| 9   |", "| --- |", "| 20  |", "| 1   |"]
        )

    def test_negative_decimal_and_exponent_numbers(self):
        lines = ["|n|", "|-|", "|-3.5|", "|1e3|", "|12|", "|+7|"]
        result = format_table(lines, sort_desc=1)
        self.assertEqual(
            [row.strip("| ") for row in result[2:]], ["1e3", "12", "+7", "-3.5"]
        )

    def test_one_cell_that_is_no_number_makes_it_text(self):
        lines = ["|n|", "|-|", "|9|", "|10|", "|x|"]
        result = format_table(lines, sort_desc=1)
        self.assertEqual([row.strip("| ") for row in result[2:]], ["x", "9", "10"])

    def test_an_empty_cell_makes_it_text(self):
        lines = ["|n|", "|-|", "|9|", "||", "|10|"]
        result = format_table(lines, sort_desc=1)
        self.assertEqual([row.strip("| ") for row in result[2:]], ["9", "10", ""])

    def test_equal_rows_keep_their_order(self):
        lines = ["|k|v|", "|-|-|", "|1|a|", "|2|b|", "|1|c|", "|2|d|"]
        result = format_table(lines, sort_desc=1)
        self.assertEqual(
            [row.split("|")[2].strip() for row in result[2:]], ["b", "d", "a", "c"]
        )

    def test_same_as_sort_with_reverse(self):
        for column in (1, 2):
            with self.subTest(column=column):
                self.assertEqual(
                    format_table(list(TABLE), sort_desc=column),
                    format_table(list(TABLE), sort=column, reverse=True),
                )

    def test_default_is_off(self):
        plain = format_table(list(TABLE))
        self.assertEqual(format_table(list(TABLE), sort_desc=None), plain)
        self.assertEqual(plain[2], "| Watermelon |     2 |")

    def test_table_with_fewer_columns_keeps_its_order(self):
        self.assertEqual(
            format_table(list(TABLE), sort_desc=3), format_table(list(TABLE))
        )

    def test_table_without_body_rows(self):
        self.assertEqual(
            format_table(["|a|", "|-|"], sort_desc=1), ["| a   |", "| --- |"]
        )

    def test_invalid_column_is_refused(self):
        for value in (0, -1, "2", True):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    format_table(list(TABLE), sort_desc=value)

    def test_with_sort_or_reverse_is_refused(self):
        with self.assertRaises(ValueError):
            format_table(list(TABLE), sort_desc=1, sort=2)
        with self.assertRaises(ValueError):
            format_table(list(TABLE), sort_desc=1, reverse=True)

    def test_orders_by_the_whole_cells_before_the_cut(self):
        result = format_table(
            ["|n|k|", "|-|-|", "|abca|1|", "|abcz|2|"], sort_desc=1, truncate=3
        )
        self.assertEqual(result[2:], ["| ab… | 2   |", "| ab… | 1   |"])

    def test_counts_the_columns_kept(self):
        lines = ["|a|b|", "|-|-|", "|1|z|", "|2|y|"]
        result = format_table(lines, sort_desc=1, columns=[2, 1])
        self.assertEqual(result[2:], ["| z   | 1   |", "| y   | 2   |"])

    def test_number_rows_numbers_the_sorted_rows(self):
        result = format_table(list(TABLE), sort_desc=2, number_rows=True)
        self.assertEqual(result[2], "| 1   | Fig        | 12000 |")
        self.assertEqual(result[4], "| 3   | Watermelon |     2 |")

    def test_result_is_stable(self):
        once = format_table(list(TABLE), sort_desc=2)
        self.assertEqual(format_table(once, sort_desc=2), once)


class FormatTextSortDescTest(unittest.TestCase):
    def test_rows_are_sorted_and_the_rest_is_untouched(self):
        self.assertEqual(format_text(TEXT, sort_desc=2), SORTED_TEXT)

    def test_every_table_is_sorted(self):
        text = "|n|\n|-|\n|1|\n|2|\n\nbetween\n\n|m|\n|-|\n|a|\n|b|\n"
        self.assertEqual(
            format_text(text, sort_desc=1),
            "| n   |\n| --- |\n| 2   |\n| 1   |\n\nbetween\n\n"
            "| m   |\n| --- |\n| b   |\n| a   |\n",
        )

    def test_default_is_off(self):
        self.assertEqual(format_text(TEXT), format_text(TEXT, sort_desc=None))
        self.assertNotEqual(format_text(TEXT), SORTED_TEXT)

    def test_invalid_use_is_refused(self):
        with self.assertRaises(ValueError):
            format_text(TEXT, sort_desc=0)
        with self.assertRaises(ValueError):
            format_text(TEXT, sort_desc=1, sort=1)
        with self.assertRaises(ValueError):
            format_text("no table\n", sort_desc=1, reverse=True)

    def test_stats_count_a_reordered_table_as_changed(self):
        stats = [0, 0]
        format_text(format_text(TEXT), sort_desc=2, stats=stats)
        self.assertEqual(stats, [1, 1])
        stats = [0, 0]
        format_text(SORTED_TEXT, sort_desc=2, stats=stats)
        self.assertEqual(stats, [1, 0])


class TabsSortDescTest(unittest.TestCase):
    def test_tab_separated_rows_are_sorted(self):
        self.assertEqual(
            tsv_to_table("name\tqty\na\t2\nb\t10\n", sort_desc=2),
            "| name | qty |\n| ---- | --- |\n| b    | 10  |\n| a    | 2   |\n",
        )


class CommandLineSortDescTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = os.path.join(directory.name, "notes.md")
        with open(self.path, "wb") as handle:
            handle.write(TEXT.encode())

    def test_option_sorts_the_rows(self):
        result = run("--sort-desc", "2", stdin=TEXT.encode())
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout.decode(), SORTED_TEXT)
        self.assertEqual(result.stderr, b"")

    def test_same_output_as_sort_with_reverse(self):
        short = run("--sort-desc", "1", stdin=TEXT.encode())
        long = run("--sort", "1", "--reverse", stdin=TEXT.encode())
        self.assertEqual(short.returncode, 0)
        self.assertEqual(short.stdout, long.stdout)

    def test_without_the_option_rows_keep_their_order(self):
        result = run(stdin=TEXT.encode())
        self.assertEqual(result.stdout.decode(), format_text(TEXT))

    def test_bad_values_are_wrong_usage(self):
        for value in ("0", "-3", "abc", "2.5"):
            with self.subTest(value=value):
                result = run(f"--sort-desc={value}", stdin=TEXT.encode())
                self.assertEqual(result.returncode, 2)
                self.assertIn(b"must be a positive whole number", result.stderr)
                self.assertEqual(result.stdout, b"")

    def test_with_sort_is_wrong_usage(self):
        result = run("--sort-desc", "1", "--sort", "2", stdin=TEXT.encode())
        self.assertEqual(result.returncode, 2)
        self.assertIn(b"--sort-desc cannot be combined with --sort", result.stderr)
        self.assertEqual(result.stdout, b"")

    def test_with_reverse_is_wrong_usage(self):
        result = run("--sort-desc", "1", "--reverse", stdin=TEXT.encode())
        self.assertEqual(result.returncode, 2)
        self.assertIn(
            b"--sort-desc cannot be combined with --reverse", result.stderr
        )
        self.assertEqual(result.stdout, b"")

    def test_with_tabs(self):
        result = run("--sort-desc", "2", "--tabs", stdin=b"a\tb\nx\t1\ny\t2\n")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(
            result.stdout.decode(),
            "| a   | b   |\n| --- | --- |\n| y   | 2   |\n| x   | 1   |\n",
        )

    def test_write_rewrites_the_file(self):
        result = run("--sort-desc", "2", "--write", self.path)
        self.assertEqual(result.returncode, 0)
        with open(self.path, "rb") as handle:
            self.assertEqual(handle.read().decode(), SORTED_TEXT)

    def test_check_reports_rows_out_of_order_and_writes_nothing(self):
        result = run("--sort-desc", "2", "--check", self.path)
        self.assertEqual(result.returncode, 1)
        self.assertIn(b"is not formatted", result.stderr)
        with open(self.path, "rb") as handle:
            self.assertEqual(handle.read().decode(), TEXT)

    def test_check_passes_once_the_rows_are_sorted(self):
        with open(self.path, "wb") as handle:
            handle.write(SORTED_TEXT.encode())
        result = run("--sort-desc", "2", "--check", self.path)
        self.assertEqual(result.returncode, 0)

    def test_help_names_the_option(self):
        self.assertIn(b"--sort-desc", run("--help").stdout)


class ReadmeSortDescTest(unittest.TestCase):
    def test_readme_example_shows_real_output(self):
        match = re.search(
            r"With\n`--sort-desc 2`, this table\n\n```markdown\n(.*?)```\n\n"
            r"becomes\n\n```markdown\n(.*?)```",
            read_readme(),
            re.DOTALL,
        )
        self.assertIsNotNone(match, "README example not found")
        self.assertEqual(format_text(match[1], sort_desc=2), match[2])


if __name__ == "__main__":
    unittest.main()
