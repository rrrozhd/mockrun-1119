import os
import re
import tempfile
import unittest

from mdtable.cli import format_text
from mdtable.format import check_truncate, format_table, truncate_chars
from mdtable.tsv import tsv_to_table

from .test_cli import run
from .test_readme import read_readme

TABLE = [
    "| Item | Note |",
    "|---|---|",
    "| Watermelon | red and green |",
    "| Fig | small |",
]
TRUNCATED = [
    "| Item  | Note  |",
    "| ----- | ----- |",
    "| Wate… | red … |",
    "| Fig   | small |",
]
TEXT = "# Stock\n\n" + "\n".join(TABLE) + "\n\nafter\n"
TRUNCATED_TEXT = "# Stock\n\n" + "\n".join(TRUNCATED) + "\n\nafter\n"


class TruncateCharsTest(unittest.TestCase):
    def test_longer_cell_keeps_one_less_and_gains_an_ellipsis(self):
        self.assertEqual(truncate_chars("Watermelon", 5), "Wate…")
        self.assertEqual(len(truncate_chars("Watermelon", 5)), 5)

    def test_cell_of_exactly_the_length_is_unchanged(self):
        self.assertEqual(truncate_chars("small", 5), "small")

    def test_shorter_and_empty_cells_are_unchanged(self):
        self.assertEqual(truncate_chars("Fig", 5), "Fig")
        self.assertEqual(truncate_chars("", 5), "")

    def test_one_over_the_length_is_cut(self):
        self.assertEqual(truncate_chars("smalls", 5), "smal…")

    def test_length_one_leaves_the_ellipsis_alone(self):
        self.assertEqual(truncate_chars("ab", 1), "…")
        self.assertEqual(truncate_chars("a", 1), "a")

    def test_characters_are_counted_not_columns(self):
        self.assertEqual(truncate_chars("東京タワー", 5), "東京タワー")
        self.assertEqual(truncate_chars("東京タワーです", 5), "東京タワ…")


class CheckTruncateTest(unittest.TestCase):
    def test_none_and_positive_integers_pass(self):
        check_truncate(None)
        check_truncate(1)
        check_truncate(40)

    def test_anything_else_is_refused(self):
        for value in (0, -1, 2.5, "3", True):
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValueError, "truncate length"):
                    check_truncate(value)


class FormatTableTruncateTest(unittest.TestCase):
    def test_long_cells_are_cut_and_short_ones_kept(self):
        self.assertEqual(format_table(list(TABLE), truncate=5), TRUNCATED)

    def test_default_is_off(self):
        plain = format_table(list(TABLE))
        self.assertEqual(format_table(list(TABLE), truncate=None), plain)
        self.assertEqual(plain[2], "| Watermelon | red and green |")

    def test_header_cells_are_cut_too(self):
        self.assertEqual(
            format_table(["|Description|", "|-|", "|x|"], truncate=5),
            ["| Desc… |", "| ----- |", "| x     |"],
        )

    def test_alignment_row_is_not_cut(self):
        result = format_table(["|a|", "|:--------:|", "|bcdef|"], truncate=3)
        self.assertEqual(result, ["|   a   |", "| :---: |", "|  bc…  |"])

    def test_length_no_cell_reaches_changes_nothing(self):
        self.assertEqual(
            format_table(list(TABLE), truncate=13), format_table(list(TABLE))
        )

    def test_invalid_length_is_refused(self):
        with self.assertRaises(ValueError):
            format_table(list(TABLE), truncate=0)

    def test_sort_orders_by_the_whole_cells(self):
        self.assertEqual(
            format_table(
                ["|n|", "|-|", "|abcz|", "|abca|"], truncate=3, sort=1
            ),
            ["| n   |", "| --- |", "| ab… |", "| ab… |"],
        )
        self.assertEqual(
            format_table(
                ["|n|k|", "|-|-|", "|abcz|2|", "|abca|1|"], truncate=3, sort=1
            )[2:],
            ["| ab… | 1   |", "| ab… | 2   |"],
        )

    def test_header_case_is_changed_before_the_cut(self):
        self.assertEqual(
            format_table(["|straße|", "|-|", "|x|"], truncate=6, header_case="upper"),
            ["| STRAS… |", "| ------ |", "| x      |"],
        )

    def test_number_rows_column_is_left_alone(self):
        lines = ["|a|", "|-|"] + ["|x|"] * 10
        result = format_table(lines, truncate=1, number_rows=True)
        self.assertEqual(result[0], "| #   | a   |")
        self.assertEqual(result[-1], "| 10  | x   |")

    def test_with_max_width_both_limits_hold(self):
        self.assertEqual(
            format_table(["|a|", "|-|", "|東京タワーです|"], truncate=6, max_width=7),
            ["| a       |", "| ------- |", "| 東京タ… |"],
        )

    def test_with_transpose_and_compact(self):
        self.assertEqual(
            format_table(
                ["|a|b|", "|-|-|", "|longer|2|"],
                truncate=4,
                transpose=True,
                compact=True,
            ),
            ["| a | lon… |", "| --- | --- |", "| b | 2 |"],
        )

    def test_result_is_stable(self):
        once = format_table(list(TABLE), truncate=5)
        self.assertEqual(format_table(once, truncate=5), once)

    def test_cut_inside_an_escaped_pipe_keeps_the_cells_apart(self):
        once = format_table(["|a|b|", "|-|-|", r"|xy\|z|2|"], truncate=3)
        self.assertEqual(once[2], "| xy… | 2   |")
        once = format_table(["|a|b|", "|-|-|", r"|xy\|z|2|"], truncate=4)
        self.assertEqual(once[2], "| xy\\… | 2   |")
        self.assertEqual(format_table(once, truncate=4), once)


class FormatTextTruncateTest(unittest.TestCase):
    def test_cells_are_cut_and_the_rest_is_untouched(self):
        self.assertEqual(format_text(TEXT, truncate=5), TRUNCATED_TEXT)

    def test_default_is_off(self):
        self.assertEqual(format_text(TEXT), format_text(TEXT, truncate=None))
        self.assertNotEqual(format_text(TEXT), TRUNCATED_TEXT)

    def test_text_outside_tables_is_not_cut(self):
        text = "a long line of prose\n\n```\n|abcdef|\n|-|\n```\n"
        self.assertEqual(format_text(text, truncate=3), text)

    def test_invalid_length_is_refused(self):
        with self.assertRaises(ValueError):
            format_text(TEXT, truncate=-2)

    def test_stats_count_a_cut_table_as_changed(self):
        stats = [0, 0]
        format_text(format_text(TEXT), truncate=5, stats=stats)
        self.assertEqual(stats, [1, 1])
        stats = [0, 0]
        format_text(TRUNCATED_TEXT, truncate=5, stats=stats)
        self.assertEqual(stats, [1, 0])


class TabsTruncateTest(unittest.TestCase):
    def test_tab_separated_cells_are_cut(self):
        self.assertEqual(
            tsv_to_table("name\tnote\nWatermelon\tred\n", truncate=5),
            "| name  | note |\n| ----- | ---- |\n| Wate… | red  |\n",
        )


class CommandLineTruncateTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = os.path.join(directory.name, "notes.md")
        with open(self.path, "wb") as handle:
            handle.write(TEXT.encode())

    def test_option_cuts_the_cells(self):
        result = run("--truncate", "5", stdin=TEXT.encode())
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout.decode(), TRUNCATED_TEXT)
        self.assertEqual(result.stderr, b"")

    def test_without_the_option_nothing_is_cut(self):
        result = run(stdin=TEXT.encode())
        self.assertEqual(result.stdout.decode(), format_text(TEXT))

    def test_bad_values_are_wrong_usage(self):
        for value in ("0", "-3", "abc", "2.5"):
            with self.subTest(value=value):
                result = run(f"--truncate={value}", stdin=TEXT.encode())
                self.assertEqual(result.returncode, 2)
                self.assertIn(b"must be a positive whole number", result.stderr)
                self.assertEqual(result.stdout, b"")

    def test_with_tabs(self):
        result = run("--truncate", "3", "--tabs", stdin=b"abcd\tb\nx\ty\n")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(
            result.stdout.decode(), "| ab… | b   |\n| --- | --- |\n| x   | y   |\n"
        )

    def test_write_rewrites_the_file(self):
        result = run("--truncate", "5", "--write", self.path)
        self.assertEqual(result.returncode, 0)
        with open(self.path, "rb") as handle:
            self.assertEqual(handle.read().decode(), TRUNCATED_TEXT)

    def test_check_reports_a_longer_cell_and_diff_shows_the_cut(self):
        result = run("--truncate", "5", "--check", "--diff", self.path)
        self.assertEqual(result.returncode, 1)
        self.assertIn(b"is not formatted", result.stderr)
        self.assertIn("+| Wate… | red … |".encode(), result.stdout)
        with open(self.path, "rb") as handle:
            self.assertEqual(handle.read().decode(), TEXT)

    def test_check_passes_once_the_cells_are_cut(self):
        with open(self.path, "wb") as handle:
            handle.write(TRUNCATED_TEXT.encode())
        result = run("--truncate", "5", "--check", self.path)
        self.assertEqual(result.returncode, 0)

    def test_help_names_the_option(self):
        self.assertIn(b"--truncate", run("--help").stdout)


class ReadmeTruncateTest(unittest.TestCase):
    def test_readme_example_shows_real_output(self):
        match = re.search(
            r"With `--truncate 10`, this\ntable\n\n```markdown\n(.*?)```\n\n"
            r"becomes\n\n```markdown\n(.*?)```",
            read_readme(),
            re.DOTALL,
        )
        self.assertIsNotNone(match, "README example not found")
        self.assertEqual(format_text(match[1], truncate=10), match[2])


if __name__ == "__main__":
    unittest.main()
