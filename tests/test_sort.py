import os
import tempfile
import unittest

from mdtable.cli import format_text
from mdtable.format import format_table, sort_rows

from .test_cli import run


def first_cells(rows):
    return [row.split("|")[1].strip() for row in rows[2:]]


class SortRowsTest(unittest.TestCase):
    def test_numbers_are_ordered_by_value(self):
        rows = [["a", "10"], ["b", "9"], ["c", "-1.5"], ["d", "1e1"], ["e", ".5"]]
        self.assertEqual(
            [row[0] for row in sort_rows(rows, 1)], ["c", "e", "b", "a", "d"]
        )

    def test_large_integers_are_not_rounded(self):
        rows = [["a", "9007199254740993"], ["b", "9007199254740992"]]
        self.assertEqual([row[0] for row in sort_rows(rows, 1)], ["b", "a"])

    def test_text_is_ordered_by_character(self):
        rows = [["pear"], ["Fig"], ["apple"]]
        self.assertEqual(sort_rows(rows, 0), [["Fig"], ["apple"], ["pear"]])

    def test_one_cell_that_is_not_a_number_makes_it_text(self):
        for other in ("n/a", "", "1,000", "5 kg", "nan", "inf", "1_0", "0x1"):
            with self.subTest(other=other):
                rows = [["10"], ["9"], [other]]
                self.assertEqual(sort_rows(rows, 0), sorted(rows))

    def test_equal_cells_keep_their_order(self):
        rows = [["b", "1"], ["a", "1.0"], ["c", "0"], ["d", "1"]]
        self.assertEqual([row[0] for row in sort_rows(rows, 1)], ["c", "b", "a", "d"])
        rows = [["b", "x"], ["a", "x"], ["c", "w"]]
        self.assertEqual([row[0] for row in sort_rows(rows, 1)], ["c", "b", "a"])


class FormatTableSortTest(unittest.TestCase):
    TABLE = ["|Item|Qty|", "|---|--:|", "|Watermelon|2|", "|Fig|12000|", "|Apple|14|"]

    def test_header_and_alignment_row_stay_on_top(self):
        self.assertEqual(
            format_table(list(self.TABLE), sort=2),
            [
                "| Item       |   Qty |",
                "| ---------- | ----: |",
                "| Watermelon |     2 |",
                "| Apple      |    14 |",
                "| Fig        | 12000 |",
            ],
        )

    def test_text_column(self):
        rows = format_table(list(self.TABLE), sort=1)
        self.assertEqual(first_cells(rows), ["Apple", "Fig", "Watermelon"])

    def test_numeric_header_does_not_matter(self):
        rows = format_table(["|x|2024|", "|-|-|", "|b|10|", "|a|9|"], sort=2)
        self.assertEqual(first_cells(rows), ["a", "b"])

    def test_without_sort_rows_keep_their_order(self):
        rows = format_table(list(self.TABLE))
        self.assertEqual(first_cells(rows), ["Watermelon", "Fig", "Apple"])

    def test_column_beyond_the_table_leaves_rows_in_order(self):
        self.assertEqual(
            format_table(list(self.TABLE), sort=3), format_table(list(self.TABLE))
        )

    def test_short_row_sorts_as_an_empty_cell(self):
        rows = format_table(["|a|b|", "|-|-|", "|x|2|", "|y|", "|z|1|"], sort=2)
        self.assertEqual(first_cells(rows), ["y", "z", "x"])

    def test_table_without_body(self):
        self.assertEqual(
            format_table(["|a|b|", "|-|-|"], sort=1), format_table(["|a|b|", "|-|-|"])
        )

    def test_sorts_on_the_whole_cell_with_max_width(self):
        table = ["|k|", "|-|", "|abcdef2|", "|abcdef1|"]
        self.assertEqual(
            format_table(table, sort=1, max_width=4)[2:],
            format_table(["|k|", "|-|", "|abcdef1|", "|abcdef2|"], max_width=4)[2:],
        )
        rows = format_table(
            ["|k|n|", "|-|-|", "|b|100000|", "|a|20|"], sort=2, max_width=3
        )
        self.assertEqual(first_cells(rows), ["a", "b"])

    def test_with_align(self):
        self.assertEqual(
            format_table(list(self.TABLE), ["right", "left"], sort=2),
            [
                "|       Item | Qty   |",
                "| ---------: | :---- |",
                "| Watermelon | 2     |",
                "|      Apple | 14    |",
                "|        Fig | 12000 |",
            ],
        )

    def test_invalid_sort_is_refused(self):
        for bad in (0, -1, 1.5, "2", True):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    format_table(list(self.TABLE), sort=bad)
                with self.assertRaises(ValueError):
                    format_text("plain\n", sort=bad)

    def test_sorting_twice_changes_nothing(self):
        once = format_table(list(self.TABLE), sort=2)
        self.assertEqual(format_table(list(once), sort=2), once)


class FormatTextSortTest(unittest.TestCase):
    def test_every_table_is_sorted_and_the_rest_untouched(self):
        text = (
            "intro | not a table\r\n\r\n"
            "|a|b|\r\n|-|-|\r\n|y|2|\r\n|x|1|\r\n"
            "\r\ntext\r\n\r\n"
            "- item\r\n\r\n  |n|\r\n  |-|\r\n  |10|\r\n  |9|\r\n"
            "\r\n```\r\n|a|\r\n|-|\r\n|2|\r\n|1|\r\n```\r\n"
        )
        self.assertEqual(
            format_text(text, sort=1),
            "intro | not a table\r\n\r\n"
            "| a   | b   |\r\n| --- | --- |\r\n| x   | 1   |\r\n| y   | 2   |\r\n"
            "\r\ntext\r\n\r\n"
            "- item\r\n\r\n  | n   |\r\n  | --- |\r\n  | 9   |\r\n  | 10  |\r\n"
            "\r\n```\r\n|a|\r\n|-|\r\n|2|\r\n|1|\r\n```\r\n",
        )

    def test_narrow_table_is_skipped_while_wide_one_is_sorted(self):
        text = "|a|\n|-|\n|2|\n|1|\n\n|a|b|\n|-|-|\n|x|2|\n|y|1|\n"
        self.assertEqual(
            format_text(text, sort=2),
            "| a   |\n| --- |\n| 2   |\n| 1   |\n\n"
            "| a   | b   |\n| --- | --- |\n| y   | 1   |\n| x   | 2   |\n",
        )


class ReverseTest(unittest.TestCase):
    TABLE = ["|Item|Qty|", "|---|--:|", "|Watermelon|2|", "|Fig|12000|", "|Apple|14|"]

    def test_numbers_largest_first(self):
        rows = [["a", "10"], ["b", "9"], ["c", "-1.5"], ["d", "100"], ["e", ".5"]]
        self.assertEqual(
            [row[0] for row in sort_rows(rows, 1, reverse=True)],
            ["d", "a", "b", "e", "c"],
        )

    def test_text_largest_first(self):
        rows = [["pear"], ["Fig"], ["apple"]]
        self.assertEqual(
            sort_rows(rows, 0, reverse=True), [["pear"], ["apple"], ["Fig"]]
        )
        # One cell that is not a number makes the column text, as ascending.
        rows = [["a", "10"], ["b", "9"], ["c", "n/a"]]
        self.assertEqual(
            [row[0] for row in sort_rows(rows, 1, reverse=True)], ["c", "b", "a"]
        )

    def test_equal_rows_keep_their_order(self):
        rows = [["a", "1"], ["b", "2"], ["c", "1.0"], ["d", "2"]]
        self.assertEqual(
            [row[0] for row in sort_rows(rows, 1, reverse=True)], ["b", "d", "a", "c"]
        )

    def test_is_the_ascending_order_backwards_without_ties(self):
        rows = [["a", "3"], ["b", "1"], ["c", "2"]]
        self.assertEqual(
            sort_rows(rows, 1, reverse=True), sort_rows(rows, 1)[::-1]
        )

    def test_format_table_keeps_header_and_alignment_row_on_top(self):
        self.assertEqual(
            format_table(list(self.TABLE), sort=2, reverse=True),
            [
                "| Item       |   Qty |",
                "| ---------- | ----: |",
                "| Fig        | 12000 |",
                "| Apple      |    14 |",
                "| Watermelon |     2 |",
            ],
        )

    def test_reverse_false_is_the_ascending_sort(self):
        self.assertEqual(
            format_table(list(self.TABLE), sort=2, reverse=False),
            format_table(list(self.TABLE), sort=2),
        )

    def test_too_few_columns_keeps_the_rows_in_order(self):
        self.assertEqual(
            format_table(list(self.TABLE), sort=3, reverse=True),
            format_table(list(self.TABLE)),
        )

    def test_sorts_on_the_whole_cell_with_max_width(self):
        table = ["|k|", "|-|", "|abcdef-1|", "|abcdef-2|"]
        self.assertEqual(
            format_table(table, sort=1, reverse=True, max_width=4)[2:],
            format_table(["|k|", "|-|", "|abcdef-2|", "|abcdef-1|"], max_width=4)[2:],
        )

    def test_reverse_without_sort_is_refused(self):
        with self.assertRaises(ValueError):
            format_table(list(self.TABLE), reverse=True)
        with self.assertRaises(ValueError):
            format_text("plain\n", reverse=True)

    def test_format_text_reverses_every_table(self):
        text = "|a|\n|-|\n|1|\n|2|\n\ntext\n\n|b|\n|-|\n|x|\n|y|\n"
        self.assertEqual(
            format_text(text, sort=1, reverse=True),
            "| a   |\n| --- |\n| 2   |\n| 1   |\n\ntext\n\n"
            "| b   |\n| --- |\n| y   |\n| x   |\n",
        )


class CommandLineSortTest(unittest.TestCase):
    MESSY = b"|a|b|\n|-|-|\n|y|10|\n|x|9|\n"
    SORTED = b"| a   | b   |\n| --- | --- |\n| x   | 9   |\n| y   | 10  |\n"
    UNSORTED = b"| a   | b   |\n| --- | --- |\n| y   | 10  |\n| x   | 9   |\n"

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = os.path.join(directory.name, "notes.md")

    def write(self, data):
        with open(self.path, "wb") as handle:
            handle.write(data)

    def test_stdin_to_stdout(self):
        for column in ("1", "2"):
            result = run("--sort", column, stdin=self.MESSY)
            self.assertEqual(result.returncode, 0)
            self.assertEqual(result.stdout, self.SORTED)
        self.assertEqual(run("--sort=3", stdin=self.MESSY).stdout, self.UNSORTED)
        self.assertEqual(run(stdin=self.MESSY).stdout, self.UNSORTED)

    def test_invalid_column_is_a_usage_error(self):
        for bad in ("0", "-1", "1.5", "two", ""):
            with self.subTest(bad=bad):
                result = run(f"--sort={bad}", stdin=self.MESSY)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, b"")
                self.assertIn(b"argument --sort", result.stderr)
                self.assertIn(b"positive whole number", result.stderr)

    def test_check_reports_rows_out_of_order(self):
        self.write(self.UNSORTED)
        self.assertEqual(run("--check", self.path).returncode, 0)
        result = run("--check", "--sort", "1", self.path)
        self.assertEqual(result.returncode, 1)
        self.assertIn(b"is not formatted", result.stderr)
        with open(self.path, "rb") as handle:
            self.assertEqual(handle.read(), self.UNSORTED)
        self.write(self.SORTED)
        self.assertEqual(run("--check", "--sort", "1", self.path).returncode, 0)

    def test_write_sorts_in_place(self):
        self.write(self.UNSORTED)
        result = run("--write", "--sort", "2", self.path)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout.decode().strip(), self.path)
        with open(self.path, "rb") as handle:
            self.assertEqual(handle.read(), self.SORTED)
        self.assertEqual(run("--write", "--sort", "2", self.path).stdout, b"")

    def test_with_align_and_max_width(self):
        result = run(
            "--sort", "2", "--align", "left,right", "--max-width", "3",
            stdin=b"|name|n|\n|-|-|\n|bravo|1000|\n|alpha|20|\n",
        )
        self.assertEqual(result.returncode, 0)
        self.assertEqual(
            result.stdout.decode(),
            "| na…  |    n |\n| :--- | ---: |\n"
            "| al…  |   20 |\n| br…  |  10… |\n",
        )

    def test_row_longer_than_header_is_still_refused(self):
        result = run("--sort", "1", stdin=b"|a|\n|-|\n|2|\n|1|x|\n")
        self.assertEqual(result.returncode, 2)
        self.assertIn(b"line 4", result.stderr)


if __name__ == "__main__":
    unittest.main()

    def test_reverse_sorts_descending(self):
        result = run("--sort", "2", "--reverse", stdin=self.MESSY)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout, self.UNSORTED)
        # The flags may come in either order.
        result = run("--reverse", "--sort", "2", stdin=self.SORTED)
        self.assertEqual(result.stdout, self.UNSORTED)

    def test_reverse_without_sort_is_a_usage_error(self):
        result = run("--reverse", stdin=self.MESSY)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, b"")
        self.assertIn(b"--reverse needs --sort", result.stderr)

    def test_reverse_with_check_and_write(self):
        self.write(self.SORTED)
        self.assertEqual(run("--check", "--sort", "2", self.path).returncode, 0)
        result = run("--check", "--sort", "2", "--reverse", self.path)
        self.assertEqual(result.returncode, 1)
        result = run("--write", "--sort", "2", "--reverse", self.path)
        self.assertEqual(result.returncode, 0)
        with open(self.path, "rb") as handle:
            self.assertEqual(handle.read(), self.UNSORTED)
        self.assertEqual(
            run("--check", "--sort", "2", "--reverse", self.path).returncode, 0
        )
