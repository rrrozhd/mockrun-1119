import os
import re
import tempfile
import unittest

from mdtable.cli import format_text
from mdtable.format import format_table, is_empty_row
from mdtable.tsv import tsv_to_table

from .test_cli import run
from .test_readme import read_readme

NBSP = " "

TABLE = [
    "| Item | Qty |",
    "|---|--:|",
    "| Watermelon | 2 |",
    "| | |",
    "| Fig | |",
    "|   |\t|",
]
DROPPED = [
    "| Item       |  Qty |",
    "| ---------- | ---: |",
    "| Watermelon |    2 |",
    "| Fig        |      |",
]
TEXT = "# Stock\n\n" + "\n".join(TABLE) + "\n\nafter\n"
DROPPED_TEXT = "# Stock\n\n" + "\n".join(DROPPED) + "\n\nafter\n"


class IsEmptyRowTest(unittest.TestCase):
    def test_rows_of_empty_cells_are_empty(self):
        for line in ["| | |", "||", "|", "|  |\t|", f"| {NBSP} | |", "  | |"]:
            with self.subTest(line=line):
                self.assertTrue(is_empty_row(line))

    def test_rows_with_any_text_are_not(self):
        for line in ["| a | |", "| | 0 |", "| | - |", "x |", r"| \| |"]:
            with self.subTest(line=line):
                self.assertFalse(is_empty_row(line))


class FormatTableDropEmptyRowsTest(unittest.TestCase):
    def test_all_empty_body_rows_are_left_out(self):
        self.assertEqual(format_table(list(TABLE), drop_empty_rows=True), DROPPED)

    def test_without_the_option_they_are_kept(self):
        kept = [
            "| Item       |  Qty |",
            "| ---------- | ---: |",
            "| Watermelon |    2 |",
            "|            |      |",
            "| Fig        |      |",
            "|            |      |",
        ]
        self.assertEqual(format_table(list(TABLE)), kept)
        self.assertEqual(format_table(list(TABLE), drop_empty_rows=False), kept)

    def test_row_with_one_filled_cell_is_kept(self):
        self.assertEqual(
            format_table(
                ["|a|b|c|", "|-|-|-|", "| | |x|", "|y| | |", "| |0| |"],
                drop_empty_rows=True,
            ),
            [
                "| a   | b   | c   |",
                "| --- | --- | --- |",
                "|     |     | x   |",
                "| y   |     |     |",
                "|     | 0   |     |",
            ],
        )

    def test_short_empty_row_is_left_out(self):
        self.assertEqual(
            format_table(["|a|b|", "|-|-|", "| |", "|1|"], drop_empty_rows=True),
            ["| a   | b   |", "| --- | --- |", "| 1   |     |"],
        )

    def test_empty_header_is_kept(self):
        self.assertEqual(
            format_table(["| | |", "|-|-|", "| | |", "|1|2|"], drop_empty_rows=True),
            ["|     |     |", "| --- | --- |", "| 1   | 2   |"],
        )

    def test_table_of_only_empty_rows_keeps_header_and_delimiter(self):
        self.assertEqual(
            format_table(["|a|b|", "|-|-|", "| | |", "|||"], drop_empty_rows=True),
            ["| a   | b   |", "| --- | --- |"],
        )

    def test_table_without_body_is_unchanged(self):
        self.assertEqual(
            format_table(["|a|", "|-|"], drop_empty_rows=True),
            ["| a   |", "| --- |"],
        )

    def test_cell_of_other_white_space_counts_as_empty(self):
        self.assertEqual(
            format_table(["|a|b|", "|-|-|", f"|{NBSP}| |", "|1|2|"], drop_empty_rows=True),
            ["| a   | b   |", "| --- | --- |", "| 1   | 2   |"],
        )

    def test_columns_are_as_wide_as_the_rows_left(self):
        self.assertEqual(
            format_table(["|a|", "|-|", f"|{NBSP * 6}|", "|xy|"], drop_empty_rows=True),
            ["| a   |", "| --- |", "| xy  |"],
        )

    def test_too_long_empty_row_is_still_refused(self):
        with self.assertRaises(ValueError):
            format_table(["|a|", "|-|", "| | |"], drop_empty_rows=True)

    def test_output_is_stable(self):
        self.assertEqual(format_table(list(DROPPED), drop_empty_rows=True), DROPPED)

    def test_with_sort_strip_and_compact(self):
        self.assertEqual(
            format_table(
                ["|n|", "|-|", "|2|", "| |", f"|{NBSP}1|", "||"],
                drop_empty_rows=True,
                sort=1,
                strip=True,
                compact=True,
            ),
            ["| n |", "| --- |", "| 1 |", "| 2 |"],
        )

    def test_without_outer_pipes(self):
        self.assertEqual(
            format_table(
                ["|a|b|", "|-|-|", "| | |", "|1|2|"],
                drop_empty_rows=True,
                outer_pipes=False,
            ),
            ["a   | b", "--- | ---", "1   | 2"],
        )


class FormatTextDropEmptyRowsTest(unittest.TestCase):
    def test_rows_go_and_the_rest_is_untouched(self):
        self.assertEqual(format_text(TEXT, drop_empty_rows=True), DROPPED_TEXT)

    def test_default_is_off(self):
        self.assertEqual(format_text(TEXT), format_text(TEXT, drop_empty_rows=False))
        self.assertIn("|            |      |\n", format_text(TEXT))

    def test_every_table_is_handled(self):
        text = "|a|\n|-|\n| |\n|1|\n\nbetween\n\n|b|\n|-|\n|2|\n| |\n| |\n\nend\n"
        self.assertEqual(
            format_text(text, drop_empty_rows=True),
            "| a   |\n| --- |\n| 1   |\n\nbetween\n\n"
            "| b   |\n| --- |\n| 2   |\n\nend\n",
        )

    def test_line_endings_are_kept(self):
        text = "x\r\n|a|\r\n|-|\r\n| |\r\n|1|\r\n| |\r\nend\n"
        self.assertEqual(
            format_text(text, drop_empty_rows=True),
            "x\r\n| a   |\r\n| --- |\r\n| 1   |\r\nend\n",
        )

    def test_last_line_without_newline_stays_without(self):
        self.assertEqual(
            format_text("|a|\n|-|\n|1|\n| |", drop_empty_rows=True),
            "| a   |\n| --- |\n| 1   |",
        )
        self.assertEqual(
            format_text("|a|\n|-|\n| |\n|1|\n", drop_empty_rows=True),
            "| a   |\n| --- |\n| 1   |\n",
        )

    def test_indented_table_keeps_its_indent(self):
        self.assertEqual(
            format_text("- item\n\n  |a|\n  |-|\n  | |\n  |1|\n", drop_empty_rows=True),
            "- item\n\n  | a   |\n  | --- |\n  | 1   |\n",
        )

    def test_table_in_code_block_is_left_alone(self):
        text = "```\n" + "\n".join(TABLE) + "\n```\n"
        self.assertEqual(format_text(text, drop_empty_rows=True), text)

    def test_error_line_number_counts_the_dropped_rows(self):
        text = "|a|\n|-|\n| |\n| |\n\n|b|\n|-|\n|1|2|\n"
        with self.assertRaisesRegex(ValueError, "^line 8: "):
            format_text(text, drop_empty_rows=True)

    def test_with_columns_a_row_is_judged_by_all_its_cells(self):
        # The second body row is empty in the column kept, but not in the input.
        text = "x\r\n|a|b|\r\n|-|-|\r\n| | |\r\n| |2|\r\n|1| |\r\nend\n"
        self.assertEqual(
            format_text(text, drop_empty_rows=True, columns=[1]),
            "x\r\n| a   |\r\n| --- |\r\n|     |\r\n| 1   |\r\nend\n",
        )

    def test_missing_column_line_number_counts_the_dropped_rows(self):
        text = "|a|b|\n|-|-|\n| |\n| |\n\n|b|\n|-|\n|1|\n"
        with self.assertRaisesRegex(ValueError, "^line 6: "):
            format_text(text, drop_empty_rows=True, columns=[2])

    def test_stats_count_a_table_that_lost_rows(self):
        stats = [0, 0]
        format_text(
            "| a   |\n| --- |\n|     |\n\n| b   |\n| --- |\n",
            drop_empty_rows=True,
            stats=stats,
        )
        self.assertEqual(stats, [2, 1])

    def test_tabs_take_the_option(self):
        self.assertEqual(
            tsv_to_table("a\tb\n\t\nx\t1\n \t \n", drop_empty_rows=True),
            "| a   | b   |\n| --- | --- |\n| x   | 1   |\n",
        )

    def test_readme_example(self):
        before, after = re.search(
            r"With `--drop-empty-rows`, this table\n\n```markdown\n(.*?)```\n\n"
            r"becomes\n\n```markdown\n(.*?)```",
            read_readme(),
            re.DOTALL,
        ).groups()
        self.assertEqual(format_text(before, drop_empty_rows=True), after)
        self.assertNotEqual(format_text(before), after)


class CommandLineDropEmptyRowsTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = os.path.join(directory.name, "notes.md")

    def save(self, text):
        with open(self.path, "wb") as handle:
            handle.write(text.encode("utf-8"))

    def test_stdin_to_stdout(self):
        result = run("--drop-empty-rows", stdin=TEXT.encode("utf-8"))
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout.decode("utf-8"), DROPPED_TEXT)

    def test_without_the_option_empty_rows_stay(self):
        result = run(stdin=TEXT.encode("utf-8"))
        self.assertEqual(result.stdout.decode("utf-8"), format_text(TEXT))

    def test_help_names_the_option(self):
        self.assertIn(b"--drop-empty-rows", run("--help").stdout)

    def test_check_reports_a_table_with_an_empty_row(self):
        self.save(format_text(TEXT))
        self.assertEqual(run("--check", self.path).returncode, 0)
        result = run("--check", "--drop-empty-rows", self.path)
        self.assertEqual(result.returncode, 1)
        self.assertIn(b"is not formatted", result.stderr)

    def test_check_passes_without_empty_rows(self):
        self.save(DROPPED_TEXT)
        result = run("--check", "--drop-empty-rows", self.path)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stderr, b"")

    def test_check_diff_shows_the_dropped_rows(self):
        self.save(format_text(TEXT))
        result = run("--check", "--diff", "--drop-empty-rows", self.path)
        self.assertEqual(result.returncode, 1)
        self.assertIn("-|            |      |", result.stdout.decode("utf-8"))

    def test_write_rewrites_the_file(self):
        self.save(TEXT)
        result = run("--write", "--drop-empty-rows", self.path)
        self.assertEqual(result.returncode, 0)
        with open(self.path, "rb") as handle:
            self.assertEqual(handle.read().decode("utf-8"), DROPPED_TEXT)
        self.assertEqual(run("--write", "--drop-empty-rows", self.path).stdout, b"")

    def test_with_tabs(self):
        result = run("--drop-empty-rows", "--tabs", stdin=b"a\tb\n\t\nx\t1\n")
        self.assertEqual(
            result.stdout.decode("utf-8"),
            "| a   | b   |\n| --- | --- |\n| x   | 1   |\n",
        )

    def test_with_stats_and_end_of_line(self):
        result = run(
            "--drop-empty-rows", "--stats", "--end-of-line", "crlf",
            stdin=b"| a   |\n| --- |\n|     |\n| 1   |\n",
        )
        self.assertEqual(result.stdout, b"| a   |\r\n| --- |\r\n| 1   |\r\n")
        self.assertIn(b"1 table found, 1 changed", result.stderr)


if __name__ == "__main__":
    unittest.main()
