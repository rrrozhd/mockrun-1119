import os
import re
import tempfile
import unittest

from mdtable.cli import format_text
from mdtable.format import (
    NoSuchColumnError,
    check_columns,
    format_table,
    parse_columns,
)
from mdtable.tsv import tsv_to_table

from .test_cli import run
from .test_readme import read_readme

TABLE = [
    "| Item | Qty | Note |",
    "|:--|--:|:-:|",
    "| Watermelon | 2 | red |",
    "| Fig | 12000 | small |",
    "| Apple |",
]
FIRST_AND_THIRD = [
    "| Item       | Note  |",
    "| :--------- | :---: |",
    "| Watermelon |  red  |",
    "| Fig        | small |",
    "| Apple      |       |",
]
THIRD_AND_FIRST = [
    "| Note  | Item       |",
    "| :---: | :--------- |",
    "|  red  | Watermelon |",
    "| small | Fig        |",
    "|       | Apple      |",
]
TEXT = "# Stock\n\n" + "\n".join(TABLE) + "\n\nafter\n"
KEPT_TEXT = "# Stock\n\n" + "\n".join(FIRST_AND_THIRD) + "\n\nafter\n"


class ParseColumnsTest(unittest.TestCase):
    def test_numbers_are_read_in_the_order_given(self):
        self.assertEqual(parse_columns("1,3"), [1, 3])
        self.assertEqual(parse_columns("3,1"), [3, 1])
        self.assertEqual(parse_columns("2"), [2])
        self.assertEqual(parse_columns("10,2,2"), [10, 2, 2])

    def test_spaces_around_a_number_are_allowed(self):
        self.assertEqual(parse_columns(" 1 , 3 "), [1, 3])

    def test_bad_entries_are_refused_and_named(self):
        for value, entry in [
            ("", ""),
            ("1,,3", ""),
            ("1,", ""),
            (",", ""),
            ("0", "0"),
            ("1,0", "0"),
            ("-1", "-1"),
            ("a", "a"),
            ("1,b", "b"),
            ("1.5", "1.5"),
            ("1-3", "1-3"),
            ("+1", "+1"),
            ("²", "²"),
        ]:
            with self.subTest(value=value):
                with self.assertRaises(ValueError) as caught:
                    parse_columns(value)
                self.assertIn(f"invalid column {entry!r}", str(caught.exception))


class CheckColumnsTest(unittest.TestCase):
    def test_none_and_lists_of_positive_integers_pass(self):
        check_columns(None)
        check_columns([1])
        check_columns([3, 1, 3])

    def test_anything_else_is_refused(self):
        for columns in ([], [0], [1, -2], [True], ["1"], [1.0], "1,3"):
            with self.subTest(columns=columns):
                with self.assertRaises(ValueError):
                    check_columns(columns)


class FormatTableColumnsTest(unittest.TestCase):
    def test_only_the_named_columns_are_kept(self):
        self.assertEqual(format_table(list(TABLE), columns=[1, 3]), FIRST_AND_THIRD)

    def test_columns_come_in_the_order_given(self):
        self.assertEqual(format_table(list(TABLE), columns=[3, 1]), THIRD_AND_FIRST)

    def test_one_column(self):
        self.assertEqual(
            format_table(list(TABLE), columns=[2]),
            ["|   Qty |", "| ----: |", "|     2 |", "| 12000 |", "|       |"],
        )

    def test_every_column_is_the_table_as_usual(self):
        self.assertEqual(
            format_table(list(TABLE), columns=[1, 2, 3]), format_table(list(TABLE))
        )

    def test_without_columns_output_is_unchanged(self):
        self.assertEqual(
            format_table(list(TABLE), columns=None), format_table(list(TABLE))
        )

    def test_a_column_given_twice_is_written_twice(self):
        self.assertEqual(
            format_table(["|a|b|", "|-|-:|", "|1|2|"], columns=[2, 2, 1]),
            [
                "|    b |    b | a   |",
                "| ---: | ---: | --- |",
                "|    2 |    2 | 1   |",
            ],
        )

    def test_width_is_that_of_the_kept_cells(self):
        self.assertEqual(
            format_table(["|a|b|", "|-|-|", "|a very long cell|2|"], columns=[2]),
            ["| b   |", "| --- |", "| 2   |"],
        )

    def test_short_delimiter_row_gives_a_plain_column(self):
        self.assertEqual(
            format_table(["|a|b|", "|:-:|", "|1|2|"], columns=[2, 1]),
            ["| b   |   a   |", "| --- | :---: |", "| 2   |   1   |"],
        )

    def test_column_beyond_the_table_is_an_error(self):
        with self.assertRaises(NoSuchColumnError) as caught:
            format_table(list(TABLE), columns=[1, 4])
        self.assertEqual(caught.exception.column, 4)
        self.assertEqual(caught.exception.columns, 3)
        self.assertEqual(
            str(caught.exception),
            "the table has only 3 columns, so there is no column 4",
        )
        with self.assertRaises(NoSuchColumnError) as caught:
            format_table(["|a|", "|-|"], columns=[2])
        self.assertEqual(
            str(caught.exception),
            "the table has only 1 column, so there is no column 2",
        )

    def test_bad_lists_are_refused(self):
        for columns in ([], [0], ["1"], [True]):
            with self.subTest(columns=columns):
                with self.assertRaises(ValueError):
                    format_table(list(TABLE), columns=columns)

    def test_long_row_is_still_refused(self):
        with self.assertRaises(ValueError) as caught:
            format_table(["|a|b|", "|-|-|", "|1|2|3|"], columns=[1])
        self.assertIn("has 3 cells", str(caught.exception))

    def test_align_counts_the_kept_columns(self):
        self.assertEqual(
            format_table(list(TABLE), ["right"], columns=[3, 1]),
            [
                "|  Note | Item       |",
                "| ----: | :--------- |",
                "|   red | Watermelon |",
                "| small | Fig        |",
                "|       | Apple      |",
            ],
        )

    def test_sort_counts_the_kept_columns(self):
        self.assertEqual(
            format_table(TABLE[:4], columns=[2, 1], sort=2),
            [
                "|   Qty | Item       |",
                "| ----: | :--------- |",
                "| 12000 | Fig        |",
                "|     2 | Watermelon |",
            ],
        )
        # The table that is left has no third column: its rows keep their order.
        self.assertEqual(
            format_table(TABLE[:4], columns=[2, 1], sort=3),
            format_table(TABLE[:4], columns=[2, 1]),
        )

    def test_with_max_width_min_width_and_header_case(self):
        self.assertEqual(
            format_table(
                list(TABLE), columns=[1], max_width=6, header_case="upper"
            ),
            ["| ITEM   |", "| :----- |", "| Water… |", "| Fig    |", "| Apple  |"],
        )
        self.assertEqual(
            format_table(["|a|b|", "|-|-|", "|1|2|"], columns=[2], min_width=5),
            ["| b     |", "| ----- |", "| 2     |"],
        )

    def test_with_compact_and_no_outer_pipes(self):
        self.assertEqual(
            format_table(list(TABLE), columns=[3, 2], compact=True),
            [
                "| Note | Qty |",
                "| :-: | --: |",
                "| red | 2 |",
                "| small | 12000 |",
                "|  |  |",
            ],
        )
        self.assertEqual(
            format_table(TABLE[:4], columns=[1, 2], outer_pipes=False),
            [
                "Item       |   Qty",
                ":--------- | ----:",
                "Watermelon |     2",
                "Fig        | 12000",
            ],
        )
        # One column left: the leading pipe stays, as for any such table.
        self.assertEqual(
            format_table(TABLE[:4], columns=[1], outer_pipes=False)[0],
            "| Item",
        )

    def test_with_strip(self):
        self.assertEqual(
            format_table(
                ["|a|b|", "|-|-|", "|1| x |"], columns=[2], strip=True
            ),
            ["| b   |", "| --- |", "| x   |"],
        )


class FormatTextColumnsTest(unittest.TestCase):
    def test_tables_keep_the_columns_and_the_rest_is_untouched(self):
        self.assertEqual(format_text(TEXT, columns=[1, 3]), KEPT_TEXT)

    def test_default_keeps_every_column(self):
        self.assertEqual(format_text(TEXT), format_text(TEXT, columns=None))
        self.assertIn("Qty", format_text(TEXT))

    def test_every_table_is_cut(self):
        text = "|a|b|\n|-|-|\n|1|2|\n\ntext\n\n|c|d|e|\n|-|-|-|\n|3|4|5|\n"
        self.assertEqual(
            format_text(text, columns=[2]),
            "| b   |\n| --- |\n| 2   |\n\ntext\n\n| d   |\n| --- |\n| 4   |\n",
        )

    def test_indent_and_line_endings_are_kept(self):
        self.assertEqual(
            format_text("- x\r\n\r\n  |a|b|\r\n  |-|-|\r\n  |1|2|\r\n", columns=[2]),
            "- x\r\n\r\n  | b   |\r\n  | --- |\r\n  | 2   |\r\n",
        )

    def test_table_in_code_block_is_left_alone(self):
        text = "```\n" + "\n".join(TABLE) + "\n```\n"
        self.assertEqual(format_text(text, columns=[1]), text)

    def test_missing_column_names_the_table_line(self):
        text = "|a|b|c|\n|-|-|-|\n|1|2|3|\n\ntext\n\n|d|e|\n|-|-|\n|4|5|\n"
        with self.assertRaises(ValueError) as caught:
            format_text(text, columns=[1, 3])
        self.assertEqual(
            str(caught.exception),
            "line 7: table has only 2 columns, so there is no column 3",
        )

    def test_stats_are_left_alone_on_a_missing_column(self):
        stats = [0, 0]
        with self.assertRaises(ValueError):
            format_text(TEXT, columns=[4], stats=stats)
        self.assertEqual(stats, [0, 0])

    def test_bad_list_is_refused_even_without_a_table(self):
        with self.assertRaises(ValueError):
            format_text("no table\n", columns=[])

    def test_tabs_take_columns(self):
        self.assertEqual(
            tsv_to_table("a\tb\tc\n1\t2\t3\n", columns=[3, 1]),
            "| c   | a   |\n| --- | --- |\n| 3   | 1   |\n",
        )

    def test_tabs_name_the_header_line_of_a_missing_column(self):
        with self.assertRaises(ValueError) as caught:
            tsv_to_table("\n\na\tb\n1\t2\n", columns=[3])
        self.assertEqual(
            str(caught.exception),
            "line 3: table has only 2 columns, so there is no column 3",
        )

    def test_readme_example(self):
        before, after, reordered = re.search(
            r"With `--columns 1,3`, this table\n\n```markdown\n(.*?)```\n\n"
            r"becomes\n\n```markdown\n(.*?)```\n\n"
            r"and with `--columns 3,1`\n\n```markdown\n(.*?)```",
            read_readme(),
            re.DOTALL,
        ).groups()
        self.assertEqual(format_text(before, columns=[1, 3]), after)
        self.assertEqual(format_text(before, columns=[3, 1]), reordered)


class CommandLineColumnsTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = os.path.join(directory.name, "notes.md")

    def save(self, text):
        with open(self.path, "wb") as handle:
            handle.write(text.encode("utf-8"))

    def read(self):
        with open(self.path, "rb") as handle:
            return handle.read().decode("utf-8")

    def test_stdin_to_stdout(self):
        result = run("--columns", "1,3", stdin=TEXT.encode())
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout.decode(), KEPT_TEXT)

    def test_order_given_is_the_order_written(self):
        result = run("--columns", "3,1", stdin=TEXT.encode())
        self.assertEqual(result.returncode, 0)
        self.assertEqual(
            result.stdout.decode(),
            "# Stock\n\n" + "\n".join(THIRD_AND_FIRST) + "\n\nafter\n",
        )

    def test_without_the_option_every_column_is_kept(self):
        result = run(stdin=TEXT.encode())
        self.assertEqual(result.stdout.decode(), format_text(TEXT))

    def test_help_names_the_option(self):
        self.assertIn(b"--columns LIST", run("--help").stdout)

    def test_bad_lists_are_wrong_usage(self):
        for value in ("", "0", "a", "1,,3", "1,", "1.5", "-1", "1,x"):
            with self.subTest(value=value):
                result = run(f"--columns={value}", stdin=TEXT.encode())
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, b"")
                self.assertIn(b"argument --columns: invalid column", result.stderr)

    def test_bad_entry_is_named(self):
        result = run("--columns", "1,x", stdin=TEXT.encode())
        self.assertIn(b"invalid column 'x'", result.stderr)

    def test_missing_column_is_reported_with_exit_code_2(self):
        result = run("--columns", "1,4", stdin=TEXT.encode())
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, b"")
        self.assertEqual(
            result.stderr.decode().strip(),
            "mdtable: stdin: line 3: table has only 3 columns, "
            "so there is no column 4",
        )

    def test_write_cuts_the_file(self):
        self.save(TEXT)
        result = run("--write", "--columns", "1,3", self.path)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(self.read(), KEPT_TEXT)

    def test_write_leaves_a_file_with_a_missing_column(self):
        self.save(TEXT)
        result = run("--write", "--columns", "5", self.path)
        self.assertEqual(result.returncode, 2)
        self.assertIn(b"notes.md: line 3", result.stderr)
        self.assertEqual(self.read(), TEXT)

    def test_check_reports_a_table_with_other_columns(self):
        self.save(format_text(TEXT))
        self.assertEqual(run("--check", self.path).returncode, 0)
        result = run("--check", "--columns", "1,3", self.path)
        self.assertEqual(result.returncode, 1)
        self.assertIn(b"is not formatted", result.stderr)

    def test_check_passes_when_the_columns_are_the_table(self):
        self.save(format_text(TEXT))
        self.assertEqual(run("--check", "--columns", "1,2,3", self.path).returncode, 0)

    def test_with_tabs(self):
        result = run("--tabs", "--columns", "2", stdin=b"a\tb\n1\t2\n")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout, b"| b   |\n| --- |\n| 2   |\n")

    def test_with_tabs_missing_column(self):
        result = run("--tabs", "--columns", "3", stdin=b"a\tb\n1\t2\n")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(
            result.stderr.decode().strip(),
            "mdtable: stdin: line 1: table has only 2 columns, "
            "so there is no column 3",
        )

    def test_with_sort_and_align(self):
        result = run(
            "--columns", "2,1", "--sort", "1", "--align", "left",
            stdin="\n".join(TABLE[:4]).encode(),
        )
        self.assertEqual(result.returncode, 0)
        self.assertEqual(
            result.stdout.decode(),
            "| Qty   | Item       |\n"
            "| :---- | :--------- |\n"
            "| 2     | Watermelon |\n"
            "| 12000 | Fig        |",
        )


if __name__ == "__main__":
    unittest.main()
