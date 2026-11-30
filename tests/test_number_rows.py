import os
import re
import tempfile
import unittest

from mdtable.cli import format_text
from mdtable.format import format_table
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
NUMBERED = [
    "| #   | Item       |   Qty |",
    "| --- | ---------- | ----: |",
    "| 1   | Watermelon |     2 |",
    "| 2   | Fig        | 12000 |",
    "| 3   | Apple      |    14 |",
]
TEXT = "# Stock\n\n" + "\n".join(TABLE) + "\n\nafter\n"
NUMBERED_TEXT = "# Stock\n\n" + "\n".join(NUMBERED) + "\n\nafter\n"


class FormatTableNumberRowsTest(unittest.TestCase):
    def test_first_column_numbers_the_body_rows_from_1(self):
        self.assertEqual(format_table(list(TABLE), number_rows=True), NUMBERED)

    def test_default_is_off(self):
        plain = format_table(list(TABLE))
        self.assertEqual(format_table(list(TABLE), number_rows=False), plain)
        self.assertEqual(plain[0], "| Item       |   Qty |")

    def test_table_without_body_gets_header_and_delimiter_cells(self):
        self.assertEqual(
            format_table(["|a|", "|-|"], number_rows=True),
            ["| #   | a   |", "| --- | --- |"],
        )

    def test_column_is_as_wide_as_its_largest_number(self):
        lines = ["|a|", "|-|"] + ["|x|"] * 1000
        result = format_table(lines, number_rows=True)
        self.assertEqual(result[0], "| #    | a   |")
        self.assertEqual(result[1], "| ---- | --- |")
        self.assertEqual(result[2], "| 1    | x   |")
        self.assertEqual(result[-1], "| 1000 | x   |")
        self.assertEqual(len({len(row) for row in result}), 1)

    def test_short_and_empty_rows_are_numbered_too(self):
        self.assertEqual(
            format_table(["|a|b|", "|-|-|", "|1|", "| | |"], number_rows=True),
            [
                "| #   | a   | b   |",
                "| --- | --- | --- |",
                "| 1   | 1   |     |",
                "| 2   |     |     |",
            ],
        )

    def test_too_long_row_is_still_refused(self):
        with self.assertRaises(ValueError):
            format_table(["|a|", "|-|", "|1|2|"], number_rows=True)

    def test_every_run_adds_a_column(self):
        self.assertEqual(
            format_table(format_table(["|a|", "|-|", "|x|"], number_rows=True),
                         number_rows=True),
            ["| #   | #   | a   |", "| --- | --- | --- |", "| 1   | 1   | x   |"],
        )

    def test_rows_are_numbered_after_sorting(self):
        self.assertEqual(
            format_table(list(TABLE), number_rows=True, sort=2, reverse=True),
            [
                "| #   | Item       |   Qty |",
                "| --- | ---------- | ----: |",
                "| 1   | Fig        | 12000 |",
                "| 2   | Apple      |    14 |",
                "| 3   | Watermelon |     2 |",
            ],
        )

    def test_dropped_rows_take_no_number(self):
        self.assertEqual(
            format_table(
                ["|a|", "|-|", "|x|", "| |", "|y|"],
                number_rows=True,
                drop_empty_rows=True,
            ),
            ["| #   | a   |", "| --- | --- |", "| 1   | x   |", "| 2   | y   |"],
        )

    def test_align_and_columns_count_the_tables_own_columns(self):
        self.assertEqual(
            format_table(
                ["|a|b|c|", "|-|-|-|", "|1|22222|3|"],
                ["right"],
                number_rows=True,
                columns=[2, 1],
            ),
            [
                "| #   |     b | a   |",
                "| --- | ----: | --- |",
                "| 1   | 22222 | 1   |",
            ],
        )

    def test_header_case_and_max_width_leave_the_column_alone(self):
        lines = ["|name|", "|-|"] + ["|abcdef|"] * 10
        result = format_table(
            lines, number_rows=True, header_case="upper", max_width=1
        )
        self.assertEqual(result[0], "| #   | …   |")
        self.assertEqual(result[-1], "| 10  | …   |")

    def test_min_width_widens_the_column(self):
        self.assertEqual(
            format_table(["|a|", "|-|", "|x|"], number_rows=True, min_width=5),
            ["| #     | a     |", "| ----- | ----- |", "| 1     | x     |"],
        )

    def test_compact(self):
        self.assertEqual(
            format_table(["|a|", "|:-:|", "|x|"], number_rows=True, compact=True),
            ["| # | a |", "| --- | :-: |", "| 1 | x |"],
        )

    def test_without_outer_pipes_the_leading_pipe_stays(self):
        # A row that starts with "#" would otherwise read as a heading.
        self.assertEqual(
            format_table(
                ["|a|", "|-|", "|x|"], number_rows=True, outer_pipes=False
            ),
            ["| #   | a", "| --- | ---", "| 1   | x"],
        )


class FormatTextNumberRowsTest(unittest.TestCase):
    def test_table_is_numbered_and_the_rest_is_untouched(self):
        self.assertEqual(format_text(TEXT, number_rows=True), NUMBERED_TEXT)

    def test_default_is_off(self):
        self.assertEqual(format_text(TEXT), format_text(TEXT, number_rows=False))
        self.assertNotIn("#   |", format_text(TEXT))

    def test_each_table_starts_again_at_1(self):
        text = "|a|\n|-|\n|x|\n|y|\n\nbetween\n\n|b|\n|-|\n|z|\n"
        self.assertEqual(
            format_text(text, number_rows=True),
            "| #   | a   |\n| --- | --- |\n| 1   | x   |\n| 2   | y   |\n"
            "\nbetween\n\n"
            "| #   | b   |\n| --- | --- |\n| 1   | z   |\n",
        )

    def test_line_endings_and_indent_are_kept(self):
        self.assertEqual(
            format_text("- item\r\n\r\n  |a|\r\n  |-|\r\n  |x|", number_rows=True),
            "- item\r\n\r\n  | #   | a   |\r\n  | --- | --- |\r\n  | 1   | x   |",
        )

    def test_with_drop_empty_rows_lines_around_stay(self):
        text = "x\n|a|\n|-|\n| |\n|1|\n| |\nend\n"
        self.assertEqual(
            format_text(text, number_rows=True, drop_empty_rows=True),
            "x\n| #   | a   |\n| --- | --- |\n| 1   | 1   |\nend\n",
        )

    def test_table_in_code_block_is_left_alone(self):
        text = "```\n" + "\n".join(TABLE) + "\n```\n"
        self.assertEqual(format_text(text, number_rows=True), text)

    def test_stats_count_a_numbered_table_as_changed(self):
        stats = [0, 0]
        format_text(NUMBERED_TEXT, number_rows=True, stats=stats)
        self.assertEqual(stats, [1, 1])


class TabsNumberRowsTest(unittest.TestCase):
    def test_tab_separated_rows_are_numbered(self):
        self.assertEqual(
            tsv_to_table("a\tb\nx\ty\n\nz\n", number_rows=True),
            "| #   | a   | b   |\n| --- | --- | --- |\n"
            "| 1   | x   | y   |\n| 2   | z   |     |\n",
        )


class CommandLineNumberRowsTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = os.path.join(directory.name, "notes.md")
        with open(self.path, "wb") as handle:
            handle.write(TEXT.encode())

    def test_flag_numbers_the_rows(self):
        result = run("--number-rows", stdin=TEXT.encode())
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout.decode(), NUMBERED_TEXT)
        self.assertEqual(result.stderr, b"")

    def test_without_the_flag_no_column_is_added(self):
        result = run(stdin=TEXT.encode())
        self.assertEqual(result.stdout.decode(), format_text(TEXT))
        self.assertNotIn(b"#   |", result.stdout)

    def test_with_sort_and_drop_empty_rows(self):
        result = run(
            "--number-rows", "--sort", "1", "--drop-empty-rows",
            stdin=b"|a|\n|-|\n|b|\n| |\n|a|\n",
        )
        self.assertEqual(
            result.stdout.decode(),
            "| #   | a   |\n| --- | --- |\n| 1   | a   |\n| 2   | b   |\n",
        )

    def test_with_tabs(self):
        result = run("--number-rows", "--tabs", stdin=b"a\tb\nx\ty\n")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(
            result.stdout.decode(),
            "| #   | a   | b   |\n| --- | --- | --- |\n| 1   | x   | y   |\n",
        )

    def test_write_rewrites_the_file(self):
        result = run("--number-rows", "--write", self.path)
        self.assertEqual(result.returncode, 0)
        with open(self.path, "rb") as handle:
            self.assertEqual(handle.read().decode(), NUMBERED_TEXT)

    def test_check_reports_a_table_and_diff_shows_the_column(self):
        result = run("--number-rows", "--check", "--diff", self.path)
        self.assertEqual(result.returncode, 1)
        self.assertIn(b"is not formatted", result.stderr)
        self.assertIn(b"+| #   | Item       |   Qty |", result.stdout)
        with open(self.path, "rb") as handle:
            self.assertEqual(handle.read().decode(), TEXT)

    def test_check_passes_a_file_without_tables(self):
        with open(self.path, "wb") as handle:
            handle.write(b"no table here\n")
        self.assertEqual(run("--number-rows", "--check", self.path).returncode, 0)

    def test_help_names_the_flag(self):
        self.assertIn(b"--number-rows", run("--help").stdout)


class ReadmeNumberRowsTest(unittest.TestCase):
    def test_readme_example_shows_real_output(self):
        match = re.search(
            r"With `--number-rows`, this table\n\n```markdown\n(.*?)```\n\n"
            r"becomes\n\n```markdown\n(.*?)```",
            read_readme(),
            re.DOTALL,
        )
        self.assertIsNotNone(match, "README example not found")
        self.assertEqual(format_text(match[1], number_rows=True), match[2])


if __name__ == "__main__":
    unittest.main()
