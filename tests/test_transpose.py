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
    "| Item | Qty | Note |",
    "|---|--:|---|",
    "| Watermelon | 2 | red |",
    "| Fig | 12000 | small |",
]
TRANSPOSED = [
    "| Item | Watermelon | Fig   |",
    "| ---- | ---------- | ----- |",
    "| Qty  | 2          | 12000 |",
    "| Note | red        | small |",
]
TEXT = "# Stock\n\n" + "\n".join(TABLE) + "\n\nafter\n"
TRANSPOSED_TEXT = "# Stock\n\n" + "\n".join(TRANSPOSED) + "\n\nafter\n"


class FormatTableTransposeTest(unittest.TestCase):
    def test_header_row_becomes_the_first_column(self):
        self.assertEqual(format_table(list(TABLE), transpose=True), TRANSPOSED)

    def test_default_is_off(self):
        plain = format_table(list(TABLE))
        self.assertEqual(format_table(list(TABLE), transpose=False), plain)
        self.assertEqual(plain[0], "| Item       |   Qty | Note  |")

    def test_more_rows_than_columns(self):
        self.assertEqual(
            format_table(["|a|b|", "|-|-|", "|1|2|", "|3|4|", "|5|6|"], transpose=True),
            [
                "| a   | 1   | 3   | 5   |",
                "| --- | --- | --- | --- |",
                "| b   | 2   | 4   | 6   |",
            ],
        )

    def test_table_without_body_becomes_one_column(self):
        self.assertEqual(
            format_table(["|a|b|c|", "|-|-|-|"], transpose=True),
            ["| a   |", "| --- |", "| b   |", "| c   |"],
        )

    def test_one_column_table_becomes_a_header_alone(self):
        self.assertEqual(
            format_table(["|a|", "|-|", "|x|", "|y|"], transpose=True),
            ["| a   | x   | y   |", "| --- | --- | --- |"],
        )

    def test_one_cell_table_stays_as_it_is(self):
        self.assertEqual(
            format_table(["|a|", "|-|"], transpose=True), ["| a   |", "| --- |"]
        )

    def test_short_rows_are_filled_with_empty_cells(self):
        self.assertEqual(
            format_table(["|a|b|", "|-|-|", "|1|", "|3|4|"], transpose=True),
            [
                "| a   | 1   | 3   |",
                "| --- | --- | --- |",
                "| b   |     | 4   |",
            ],
        )

    def test_too_long_row_is_still_refused(self):
        with self.assertRaises(ValueError):
            format_table(["|a|", "|-|", "|1|2|"], transpose=True)

    def test_alignments_are_not_kept(self):
        result = format_table(["|a|b|", "|:-:|--:|", "|1|2|"], transpose=True)
        self.assertEqual(result[1], "| --- | --- |")

    def test_escaped_pipe_stays_in_its_cell(self):
        self.assertEqual(
            format_table(["|a|b|", "|-|-|", r"|x \| y|2|"], transpose=True),
            [r"| a   | x \| y |", "| --- | ------ |", "| b   | 2      |"],
        )

    def test_twice_gives_the_rows_and_columns_back(self):
        once = format_table(list(TABLE), transpose=True)
        self.assertEqual(
            format_table(once, transpose=True),
            [
                "| Item       | Qty   | Note  |",
                "| ---------- | ----- | ----- |",
                "| Watermelon | 2     | red   |",
                "| Fig        | 12000 | small |",
            ],
        )

    def test_columns_and_drop_empty_rows_choose_what_is_transposed(self):
        self.assertEqual(
            format_table(
                ["|a|b|c|", "|-|-|-|", "|1|2|3|", "| | | |", "|4|5|6|"],
                transpose=True,
                columns=[3, 1],
                drop_empty_rows=True,
            ),
            ["| c   | 3   | 6   |", "| --- | --- | --- |", "| a   | 1   | 4   |"],
        )

    def test_align_and_sort_count_the_new_columns(self):
        self.assertEqual(
            format_table(
                ["|n|b|a|", "|-|-|-|", "|x|20|3|", "|yyyy|1|10|"],
                ["left", "left", "right"],
                transpose=True,
                sort=2,
            ),
            [
                "| n    | x    | yyyy |",
                "| :--- | :--- | ---: |",
                "| a    | 3    |   10 |",
                "| b    | 20   |    1 |",
            ],
        )

    def test_header_case_changes_the_new_header(self):
        self.assertEqual(
            format_table(
                ["|item|qty|", "|-|-|", "|fig|2|"], transpose=True, header_case="upper"
            ),
            ["| ITEM | FIG |", "| ---- | --- |", "| qty  | 2   |"],
        )

    def test_number_rows_numbers_the_new_rows(self):
        self.assertEqual(
            format_table(list(TABLE), transpose=True, number_rows=True),
            [
                "| #   | Item | Watermelon | Fig   |",
                "| --- | ---- | ---------- | ----- |",
                "| 1   | Qty  | 2          | 12000 |",
                "| 2   | Note | red        | small |",
            ],
        )

    def test_compact_and_no_outer_pipes(self):
        self.assertEqual(
            format_table(
                ["|a|b|", "|-|-|", "|1|2|"],
                transpose=True,
                compact=True,
                outer_pipes=False,
            ),
            ["a | 1", "--- | ---", "b | 2"],
        )


class FormatTextTransposeTest(unittest.TestCase):
    def test_table_is_transposed_and_the_rest_is_untouched(self):
        self.assertEqual(format_text(TEXT, transpose=True), TRANSPOSED_TEXT)

    def test_default_is_off(self):
        self.assertEqual(format_text(TEXT), format_text(TEXT, transpose=False))
        self.assertNotEqual(format_text(TEXT), TRANSPOSED_TEXT)

    def test_table_that_grows_and_one_that_shrinks(self):
        text = "x\n|a|b|c|\n|-|-|-|\nbetween\n|d|\n|-|\n|1|\n|2|\nend\n"
        self.assertEqual(
            format_text(text, transpose=True),
            "x\n| a   |\n| --- |\n| b   |\n| c   |\nbetween\n"
            "| d   | 1   | 2   |\n| --- | --- | --- |\nend\n",
        )

    def test_line_endings_and_indent_are_kept(self):
        self.assertEqual(
            format_text("- item\r\n\r\n  |a|b|c|\r\n  |-|-|-|", transpose=True),
            "- item\r\n\r\n  | a   |\r\n  | --- |\r\n  | b   |\r\n  | c   |",
        )

    def test_last_line_keeps_its_ending_when_the_table_shrinks(self):
        self.assertEqual(
            format_text("|a|\n|-|\n|x|\n|y|", transpose=True),
            "| a   | x   | y   |\n| --- | --- | --- |",
        )
        self.assertEqual(
            format_text("|a|\r\n|-|\r\n|x|\r\n|y|\r\n", transpose=True),
            "| a   | x   | y   |\r\n| --- | --- | --- |\r\n",
        )

    def test_with_drop_empty_rows_lines_around_stay(self):
        text = "x\n|a|b|\n|-|-|\n| | |\n|1|2|\n| | |\nend\n"
        self.assertEqual(
            format_text(text, transpose=True, drop_empty_rows=True),
            "x\n| a   | 1   |\n| --- | --- |\n| b   | 2   |\nend\n",
        )

    def test_too_long_row_is_reported_with_its_line(self):
        text = "|a|\n|-|\n|x|\n|y|\n\n|b|\n|-|\n|1|2|\n"
        with self.assertRaisesRegex(ValueError, "line 8: table row has 2 cells"):
            format_text(text, transpose=True)

    def test_table_in_code_block_is_left_alone(self):
        text = "```\n" + "\n".join(TABLE) + "\n```\n"
        self.assertEqual(format_text(text, transpose=True), text)

    def test_stats_count_a_transposed_table_as_changed(self):
        stats = [0, 0]
        format_text(TRANSPOSED_TEXT, transpose=True, stats=stats)
        self.assertEqual(stats, [1, 1])


class TabsTransposeTest(unittest.TestCase):
    def test_tab_separated_rows_are_transposed(self):
        self.assertEqual(
            tsv_to_table("a\tb\nx\ty\n\nz\n", transpose=True),
            "| a   | x   | z   |\n| --- | --- | --- |\n| b   | y   |     |\n",
        )


class CommandLineTransposeTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = os.path.join(directory.name, "notes.md")
        with open(self.path, "wb") as handle:
            handle.write(TEXT.encode())

    def test_flag_transposes_the_table(self):
        result = run("--transpose", stdin=TEXT.encode())
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout.decode(), TRANSPOSED_TEXT)
        self.assertEqual(result.stderr, b"")

    def test_without_the_flag_nothing_is_transposed(self):
        result = run(stdin=TEXT.encode())
        self.assertEqual(result.stdout.decode(), format_text(TEXT))

    def test_with_align_and_header_case(self):
        result = run(
            "--transpose", "--align", "left,right", "--header-case", "upper",
            stdin=b"|a|b|\n|-|-|\n|x|22222|\n",
        )
        self.assertEqual(
            result.stdout.decode(),
            "| A    |     X |\n| :--- | ----: |\n| b    | 22222 |\n",
        )

    def test_with_tabs(self):
        result = run("--transpose", "--tabs", stdin=b"a\tb\nx\ty\n")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(
            result.stdout.decode(), "| a   | x   |\n| --- | --- |\n| b   | y   |\n"
        )

    def test_write_rewrites_the_file(self):
        result = run("--transpose", "--write", self.path)
        self.assertEqual(result.returncode, 0)
        with open(self.path, "rb") as handle:
            self.assertEqual(handle.read().decode(), TRANSPOSED_TEXT)

    def test_check_reports_a_table_and_diff_shows_the_new_rows(self):
        result = run("--transpose", "--check", "--diff", self.path)
        self.assertEqual(result.returncode, 1)
        self.assertIn(b"is not formatted", result.stderr)
        self.assertIn(b"+| Qty  | 2          | 12000 |", result.stdout)
        with open(self.path, "rb") as handle:
            self.assertEqual(handle.read().decode(), TEXT)

    def test_too_long_row_fails_with_its_line_number(self):
        result = run("--transpose", stdin=b"|a|\n|-|\n|1|2|\n")
        self.assertEqual(result.returncode, 2)
        self.assertIn(b"line 3: table row has 2 cells", result.stderr)
        self.assertEqual(result.stdout, b"")

    def test_help_names_the_flag(self):
        self.assertIn(b"--transpose", run("--help").stdout)


class ReadmeTransposeTest(unittest.TestCase):
    def test_readme_example_shows_real_output(self):
        match = re.search(
            r"With `--transpose`,\nthis table\n\n```markdown\n(.*?)```\n\n"
            r"becomes\n\n```markdown\n(.*?)```",
            read_readme(),
            re.DOTALL,
        )
        self.assertIsNotNone(match, "README example not found")
        self.assertEqual(format_text(match[1], transpose=True), match[2])


if __name__ == "__main__":
    unittest.main()
