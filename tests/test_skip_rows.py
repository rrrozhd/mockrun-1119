import os
import tempfile
import unittest

from mdtable.cli import format_text
from mdtable.format import RowTooLongError, check_skip_rows, format_table
from mdtable.tsv import tsv_to_table

from .test_cli import run

TABLE = ["|Item|Qty|", "|---|--:|", "|Watermelon|2|", "|Fig|12000|", "|Apple|14|"]
TEXT = "\n".join(TABLE) + "\n"
HEADER_ONLY = "| Item |  Qty |\n| ---- | ---: |\n"
LAST_TWO = (
    "| Item  |   Qty |\n"
    "| ----- | ----: |\n"
    "| Fig   | 12000 |\n"
    "| Apple |    14 |\n"
)
LAST_ONE = "| Item  |  Qty |\n| ----- | ---: |\n| Apple |   14 |\n"


class SkipRowsTest(unittest.TestCase):
    def test_drops_first_rows_and_keeps_header_and_alignment_row(self):
        self.assertEqual(
            format_table(list(TABLE), skip_rows=1), LAST_TWO.splitlines()
        )

    def test_columns_are_as_wide_as_the_rows_kept(self):
        self.assertEqual(
            format_table(list(TABLE), skip_rows=2), LAST_ONE.splitlines()
        )

    def test_zero_leaves_the_table_whole(self):
        self.assertEqual(
            format_table(list(TABLE), skip_rows=0), format_table(list(TABLE))
        )

    def test_as_many_rows_or_more_leaves_just_the_header(self):
        for count in (3, 4, 1000):
            with self.subTest(count=count):
                self.assertEqual(
                    format_table(list(TABLE), skip_rows=count),
                    HEADER_ONLY.splitlines(),
                )

    def test_table_without_body_rows(self):
        self.assertEqual(
            format_table(["|a|", "|-|"], skip_rows=2), ["| a   |", "| --- |"]
        )

    def test_without_it_nothing_is_left_out(self):
        self.assertEqual(
            format_table(list(TABLE), skip_rows=None), format_table(list(TABLE))
        )
        self.assertEqual(len(format_table(list(TABLE))), 5)

    def test_invalid_counts_are_refused(self):
        for count in (-1, -5, 1.5, "2", True):
            with self.subTest(count=count):
                with self.assertRaises(ValueError):
                    format_table(list(TABLE), skip_rows=count)
                with self.assertRaises(ValueError):
                    check_skip_rows(count)
        check_skip_rows(None)
        check_skip_rows(0)

    def test_rows_are_counted_after_sort(self):
        self.assertEqual(
            format_table(list(TABLE), sort=2, skip_rows=1),
            [
                "| Item  |   Qty |",
                "| ----- | ----: |",
                "| Apple |    14 |",
                "| Fig   | 12000 |",
            ],
        )
        self.assertEqual(
            format_table(list(TABLE), sort_desc=2, skip_rows=2)[2:],
            ["| Watermelon |    2 |"],
        )

    def test_rows_are_counted_after_drop_empty_rows(self):
        self.assertEqual(
            format_table(
                ["|a|", "|-|", "| |", "|x|", "|y|", "|z|"],
                drop_empty_rows=True,
                skip_rows=2,
            ),
            ["| a   |", "| --- |", "| z   |"],
        )

    def test_empty_rows_count_when_they_are_not_dropped(self):
        self.assertEqual(
            format_table(["|a|", "|-|", "| |", "|x|"], skip_rows=1),
            ["| a   |", "| --- |", "| x   |"],
        )

    def test_max_rows_counts_the_rows_left(self):
        self.assertEqual(
            format_table(list(TABLE), skip_rows=1, max_rows=1),
            ["| Item |   Qty |", "| ---- | ----: |", "| Fig  | 12000 |"],
        )
        self.assertEqual(
            format_table(list(TABLE), skip_rows=1, max_rows=5),
            LAST_TWO.splitlines(),
        )
        self.assertEqual(
            format_table(list(TABLE), skip_rows=3, max_rows=2),
            HEADER_ONLY.splitlines(),
        )

    def test_number_rows_numbers_the_rows_kept(self):
        self.assertEqual(
            format_table(list(TABLE), number_rows=True, skip_rows=1),
            [
                "| #   | Item  |   Qty |",
                "| --- | ----- | ----: |",
                "| 1   | Fig   | 12000 |",
                "| 2   | Apple |    14 |",
            ],
        )

    def test_with_transpose_the_new_tables_rows_are_counted(self):
        self.assertEqual(
            format_table(
                ["|a|b|c|", "|-|-|-|", "|1|2|3|"], transpose=True, skip_rows=1
            ),
            ["| a   | 1   |", "| --- | --- |", "| c   | 3   |"],
        )

    def test_with_compact_and_no_outer_pipes(self):
        self.assertEqual(
            format_table(list(TABLE), compact=True, skip_rows=2),
            ["| Item | Qty |", "| --- | --: |", "| Apple | 14 |"],
        )
        self.assertEqual(
            format_table(list(TABLE), outer_pipes=False, skip_rows=2),
            ["Item  |  Qty", "----- | ---:", "Apple |   14"],
        )

    def test_too_long_row_is_refused_even_when_left_out(self):
        with self.assertRaises(RowTooLongError):
            format_table(["|a|", "|-|", "|y|z|", "|x|"], skip_rows=1)


class FormatTextSkipRowsTest(unittest.TestCase):
    def test_every_table_is_cut_and_the_rest_untouched(self):
        text = (
            "# Stock\n\n" + TEXT + "\nbetween\n\n|a|\n|-|\n|1|\n|2|\n|3|\n"
            "\n```\n|a|\n|-|\n|1|\n|2|\n|3|\n```\nend\n"
        )
        self.assertEqual(
            format_text(text, skip_rows=1),
            "# Stock\n\n" + LAST_TWO + "\nbetween\n\n"
            "| a   |\n| --- |\n| 2   |\n| 3   |\n"
            "\n```\n|a|\n|-|\n|1|\n|2|\n|3|\n```\nend\n",
        )

    def test_shorter_tables_keep_just_their_header(self):
        text = TEXT + "\n|a|\n|-|\n|1|\n\nend\n"
        self.assertEqual(
            format_text(text, skip_rows=2),
            LAST_ONE + "\n| a   |\n| --- |\n\nend\n",
        )

    def test_without_it_the_output_is_as_before(self):
        self.assertEqual(format_text(TEXT, skip_rows=None), format_text(TEXT))
        self.assertEqual(format_text(TEXT, skip_rows=0), format_text(TEXT))
        self.assertEqual(len(format_text(TEXT).splitlines()), 5)

    def test_more_than_the_rows(self):
        self.assertEqual(
            format_text("x\n" + TEXT + "y\n", skip_rows=9),
            "x\n" + HEADER_ONLY + "y\n",
        )

    def test_indented_table(self):
        self.assertEqual(
            format_text("- item\n\n  |a|\n  |-|\n  |1|\n  |2|\n", skip_rows=1),
            "- item\n\n  | a   |\n  | --- |\n  | 2   |\n",
        )

    def test_line_endings_are_kept(self):
        self.assertEqual(
            format_text("|a|\r\n|-|\r\n|1|\r\n|2|\r\n|3|\r\nend\r\n", skip_rows=2),
            "| a   |\r\n| --- |\r\n| 3   |\r\nend\r\n",
        )

    def test_each_kept_row_keeps_its_own_line_ending(self):
        self.assertEqual(
            format_text("|a|\n|-|\n|1|\r\n|2|\n|3|\r\n|4|\nend\n", skip_rows=1),
            "| a   |\n| --- |\n| 2   |\n| 3   |\r\n| 4   |\nend\n",
        )
        self.assertEqual(
            format_text(
                "|a|\n|-|\n|1|\r\n|2|\n|3|\r\n|4|\nend\n", skip_rows=1, max_rows=2
            ),
            "| a   |\n| --- |\n| 2   |\n| 3   |\nend\n",
        )

    def test_last_line_without_newline_stays_without_one(self):
        self.assertEqual(
            format_text("|a|\n|-|\n|1|\n|2|", skip_rows=1), "| a   |\n| --- |\n| 2   |"
        )
        self.assertEqual(format_text("|a|\n|-|\n|1|", skip_rows=1), "| a   |\n| --- |")
        self.assertEqual(format_text("|a|\n|-|\n|1|", skip_rows=5), "| a   |\n| --- |")

    def test_with_drop_empty_rows(self):
        self.assertEqual(
            format_text(
                "|a|\n|-|\n| |\n|x|\n| |\n|y|\n|z|\nend\n",
                drop_empty_rows=True,
                skip_rows=1,
            ),
            "| a   |\n| --- |\n| y   |\n| z   |\nend\n",
        )

    def test_with_drop_empty_rows_and_max_rows(self):
        self.assertEqual(
            format_text(
                "|a|\n|-|\n| |\n|x|\n| |\n|y|\n|z|\nend\n",
                drop_empty_rows=True,
                skip_rows=1,
                max_rows=1,
            ),
            "| a   |\n| --- |\n| y   |\nend\n",
        )

    def test_with_transpose(self):
        self.assertEqual(
            format_text("|a|b|c|\n|-|-|-|\n|1|2|3|\nend\n", transpose=True, skip_rows=1),
            "| a   | 1   |\n| --- | --- |\n| c   | 3   |\nend\n",
        )

    def test_invalid_count_is_refused(self):
        with self.assertRaises(ValueError):
            format_text(TEXT, skip_rows=-1)
        with self.assertRaises(ValueError):
            format_text("no table\n", skip_rows=-1)

    def test_too_long_row_is_reported_with_its_line(self):
        with self.assertRaisesRegex(ValueError, "line 3"):
            format_text("|a|\n|-|\n|y|z|\n|x|\n", skip_rows=1)

    def test_stats_count_a_table_it_cuts(self):
        tidy = format_text(TEXT)
        stats = [0, 0]
        format_text(tidy, skip_rows=0, stats=stats)
        self.assertEqual(stats, [1, 0])
        format_text(tidy, skip_rows=1, stats=stats)
        self.assertEqual(stats, [2, 1])

    def test_tabs(self):
        self.assertEqual(
            tsv_to_table("Item\tQty\nFig\t2\nApple\t14\n", skip_rows=1),
            "| Item  | Qty |\n| ----- | --- |\n| Apple | 14  |\n",
        )


class CommandLineSkipRowsTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = directory.name

    def path(self, name, text):
        path = os.path.join(self.directory, name)
        with open(path, "wb") as handle:
            handle.write(text.encode("utf-8"))
        return path

    def test_first_rows_are_dropped(self):
        result = run("--skip-rows", "1", stdin=TEXT.encode())
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout.decode(), LAST_TWO)

    def test_equals_form(self):
        result = run("--skip-rows=2", stdin=TEXT.encode())
        self.assertEqual(result.stdout.decode(), LAST_ONE)

    def test_zero_changes_nothing(self):
        result = run("--skip-rows", "0", stdin=TEXT.encode())
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout.decode(), format_text(TEXT))

    def test_more_than_the_rows_leaves_just_the_header(self):
        for value in ("3", "50"):
            with self.subTest(value=value):
                result = run("--skip-rows", value, stdin=TEXT.encode())
                self.assertEqual(result.returncode, 0)
                self.assertEqual(result.stdout.decode(), HEADER_ONLY)

    def test_without_the_option_the_output_is_unchanged(self):
        result = run(stdin=TEXT.encode())
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout.decode(), format_text(TEXT))
        self.assertIn("Watermelon", result.stdout.decode())

    def test_invalid_counts_are_wrong_usage(self):
        for value in ("-1", "-0.5", "1.5", "two", ""):
            for args in (("--skip-rows", value), ("--skip-rows=" + value,)):
                with self.subTest(args=args):
                    result = run(*args, stdin=TEXT.encode())
                    self.assertEqual(result.returncode, 2)
                    self.assertEqual(result.stdout, b"")
                    self.assertIn(b"--skip-rows", result.stderr)
                    self.assertIn(b"0 or more", result.stderr)

    def test_needs_a_value(self):
        result = run("--skip-rows", stdin=TEXT.encode())
        self.assertEqual(result.returncode, 2)

    def test_check(self):
        tidy = self.path("tidy.md", format_text(TEXT))
        self.assertEqual(run("--check", "--skip-rows", "0", tidy).returncode, 0)
        self.assertEqual(run("--check", "--skip-rows", "1", tidy).returncode, 1)
        bare = self.path("bare.md", HEADER_ONLY)
        self.assertEqual(run("--check", "--skip-rows", "1", bare).returncode, 0)

    def test_check_diff(self):
        tidy = self.path("tidy.md", format_text(TEXT))
        result = run("--check", "--diff", "--skip-rows", "1", tidy)
        self.assertEqual(result.returncode, 1)
        self.assertIn("-| Watermelon |     2 |", result.stdout.decode())

    def test_write(self):
        path = self.path("notes.md", "top\n\n" + TEXT + "\nend\n")
        result = run("--write", "--skip-rows", "1", path)
        self.assertEqual(result.returncode, 0)
        with open(path, encoding="utf-8", newline="") as handle:
            self.assertEqual(handle.read(), "top\n\n" + LAST_TWO + "\nend\n")

    def test_with_max_rows_gives_the_rows_in_between(self):
        result = run("--skip-rows", "1", "--max-rows", "1", stdin=TEXT.encode())
        self.assertEqual(result.returncode, 0)
        self.assertEqual(
            result.stdout.decode(),
            "| Item |   Qty |\n| ---- | ----: |\n| Fig  | 12000 |\n",
        )

    def test_with_sort_desc_drops_the_largest(self):
        result = run("--sort-desc", "2", "--skip-rows", "1", stdin=TEXT.encode())
        self.assertEqual(result.returncode, 0)
        self.assertEqual(
            result.stdout.decode(),
            "| Item       |  Qty |\n| ---------- | ---: |\n"
            "| Apple      |   14 |\n| Watermelon |    2 |\n",
        )

    def test_with_tabs(self):
        result = run("--tabs", "--skip-rows", "1", stdin=b"Item\tQty\nFig\t2\nApple\t14\n")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(
            result.stdout.decode(), "| Item  | Qty |\n| ----- | --- |\n| Apple | 14  |\n"
        )

    def test_with_stats(self):
        result = run("--stats", "--skip-rows", "1", stdin=format_text(TEXT).encode())
        self.assertIn(b"1 table found, 1 changed", result.stderr)

    def test_help_lists_the_option(self):
        self.assertIn("--skip-rows", run("--help").stdout.decode())


if __name__ == "__main__":
    unittest.main()
