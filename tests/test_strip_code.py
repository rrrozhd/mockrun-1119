import os
import tempfile
import unittest

from mdtable.cli import format_text
from mdtable.format import format_table, is_empty_row, strip_code
from mdtable.tsv import tsv_to_table

from .test_cli import run

TABLE = ["|`name`|Use|", "|---|--:|", "|`--check`|exit `1` now|", "|plain|none|"]
TEXT = "\n".join(TABLE) + "\n"
STRIPPED = (
    "| name    |        Use |\n"
    "| ------- | ---------: |\n"
    "| --check | exit 1 now |\n"
    "| plain   |       none |\n"
)


class StripCodeTest(unittest.TestCase):
    def test_backticks_go_and_the_text_stays(self):
        self.assertEqual(strip_code("`foo`"), "foo")
        self.assertEqual(strip_code("run `a` then `b c`"), "run a then b c")

    def test_cell_without_code_is_unchanged(self):
        for cell in ("", "plain", "a * b", "it's", "a \\| b"):
            with self.subTest(cell=cell):
                self.assertEqual(strip_code(cell), cell)

    def test_longer_runs(self):
        self.assertEqual(strip_code("``foo``"), "foo")
        self.assertEqual(strip_code("``a`b``"), "a`b")
        self.assertEqual(strip_code("`a``b`"), "a``b")

    def test_one_space_at_both_ends_goes(self):
        self.assertEqual(strip_code("`` a`b ``"), "a`b")
        self.assertEqual(strip_code("x `  a  ` y"), "x  a  y")
        self.assertEqual(strip_code("x ` a` y"), "x  a y")
        self.assertEqual(strip_code("x `a ` y"), "x a  y")

    def test_span_of_spaces_keeps_them(self):
        self.assertEqual(strip_code("a`  `b"), "a  b")

    def test_unmatched_backticks_are_kept(self):
        self.assertEqual(strip_code("a ` b"), "a ` b")
        self.assertEqual(strip_code("``a`"), "``a`")
        self.assertEqual(strip_code("``a` then `b`"), "``athenb`")
        self.assertEqual(strip_code("```"), "```")

    def test_span_ends_at_the_next_run_of_the_same_length(self):
        self.assertEqual(strip_code("`a`` then `b`"), "a`` then b`")

    def test_escaped_backtick_opens_nothing(self):
        self.assertEqual(strip_code("\\`a`"), "\\`a`")
        self.assertEqual(strip_code("\\`a` and `b`"), "\\`aandb`")
        self.assertEqual(strip_code("\\\\`a`"), "\\\\a")

    def test_backslash_inside_a_span_is_text(self):
        self.assertEqual(strip_code("`a\\`b`"), "a\\b`")
        self.assertEqual(strip_code("`a\\|b`"), "a\\|b")

    def test_other_characters(self):
        self.assertEqual(strip_code("`東京` é `🗼`"), "東京 é 🗼")


class FormatTableStripCodeTest(unittest.TestCase):
    def test_header_and_body_and_widths(self):
        self.assertEqual(
            format_table(list(TABLE), strip_code=True), STRIPPED.splitlines()
        )

    def test_without_it_backticks_stay(self):
        self.assertEqual(
            format_table(list(TABLE)), format_table(list(TABLE), strip_code=False)
        )
        self.assertIn("`--check`", format_table(list(TABLE))[2])

    def test_delimiter_row_is_left_alone(self):
        self.assertEqual(
            format_table(["|`a`|b|", "|:-:|--:|", "|`c`|d|"], strip_code=True),
            ["|   a   |    b |", "| :---: | ---: |", "|   c   |    d |"],
        )

    def test_spaces_left_at_the_ends_go(self):
        self.assertEqual(
            format_table(["|a|", "|-|", "|`  x  `|", "|` `|"], strip_code=True),
            ["| a   |", "| --- |", "| x   |", "|     |"],
        )

    def test_result_is_stable(self):
        rows = format_table(list(TABLE), strip_code=True)
        self.assertEqual(format_table(rows, strip_code=True), rows)
        self.assertEqual(format_table(rows), rows)

    def test_escaped_pipe_in_code_stays_one_cell(self):
        self.assertEqual(
            format_table(["|a|b|", "|-|-|", "|`x\\|y`|z|"], strip_code=True),
            ["| a    | b   |", "| ---- | --- |", "| x\\|y | z   |"],
        )

    def test_wide_characters(self):
        self.assertEqual(
            format_table(["|`東京`|", "|-|", "|ab|"], strip_code=True),
            ["| 東京 |", "| ---- |", "| ab   |"],
        )

    def test_sort_sees_the_stripped_cells(self):
        self.assertEqual(
            format_table(
                ["|n|", "|-|", "|`10`|", "|9|"], strip_code=True, sort=1
            ),
            ["| n   |", "| --- |", "| 9   |", "| 10  |"],
        )

    def test_max_width_and_truncate_see_the_stripped_cells(self):
        lines = ["|a|", "|-|", "|`abcd`|"]
        self.assertEqual(
            format_table(list(lines), strip_code=True, max_width=4)[2], "| abcd |"
        )
        self.assertEqual(
            format_table(list(lines), strip_code=True, truncate=4)[2], "| abcd |"
        )

    def test_before_strip(self):
        self.assertEqual(
            format_table(
                ["|a|", "|-|", "|` x `|"], strip_code=True, strip=True
            )[2],
            "| x   |",
        )

    def test_with_header_case_compact_columns_and_number_rows(self):
        self.assertEqual(
            format_table(
                list(TABLE),
                strip_code=True,
                header_case="upper",
                compact=True,
                columns=[2, 1],
                number_rows=True,
            ),
            [
                "| # | USE | NAME |",
                "| --- | --: | --- |",
                "| 1 | exit 1 now | --check |",
                "| 2 | none | plain |",
            ],
        )

    def test_with_transpose_and_no_outer_pipes(self):
        self.assertEqual(
            format_table(
                ["|`k`|`v`|", "|-|-|", "|`a`|`b`|"],
                strip_code=True,
                transpose=True,
                outer_pipes=False,
            ),
            ["k   | a", "--- | ---", "v   | b"],
        )

    def test_row_emptied_is_dropped_with_drop_empty_rows(self):
        self.assertEqual(
            format_table(
                ["|a|", "|-|", "|` `|", "|`x`|"],
                strip_code=True,
                drop_empty_rows=True,
            ),
            ["| a   |", "| --- |", "| x   |"],
        )

    def test_is_empty_row(self):
        self.assertFalse(is_empty_row("|` `|"))
        self.assertTrue(is_empty_row("|` `|  |", strip_code=True))
        self.assertFalse(is_empty_row("|`x`|", strip_code=True))


class FormatTextStripCodeTest(unittest.TestCase):
    def test_text_outside_tables_is_untouched(self):
        text = (
            "Use `mdtable` here.\n\n" + TEXT + "\n```\n|`a`|\n|-|\n```\n"
            "\n  |`ef`|\n  |-|\n  |`gh`|\n"
        )
        self.assertEqual(
            format_text(text, strip_code=True),
            "Use `mdtable` here.\n\n" + STRIPPED + "\n```\n|`a`|\n|-|\n```\n"
            "\n  | ef  |\n  | --- |\n  | gh  |\n",
        )

    def test_without_it_the_output_is_as_before(self):
        self.assertEqual(format_text(TEXT, strip_code=False), format_text(TEXT))
        self.assertEqual(
            format_text(TEXT).splitlines()[2], "| `--check` | exit `1` now |"
        )

    def test_line_endings_are_kept(self):
        self.assertEqual(
            format_text("|`a`|\r\n|-|\r\n|`b`|", strip_code=True),
            "| a   |\r\n| --- |\r\n| b   |",
        )

    def test_dropped_row_goes_with_its_line_ending(self):
        self.assertEqual(
            format_text(
                "|a|\n|-|\n|` `|\r\n|`x`|\nend\n",
                strip_code=True,
                drop_empty_rows=True,
            ),
            "| a   |\n| --- |\n| x   |\nend\n",
        )

    def test_stats_count_a_table_it_changes(self):
        tidy = format_text("|a|\n|-|\n|`b`|\n")
        stats = [0, 0]
        format_text(tidy, stats=stats)
        self.assertEqual(stats, [1, 0])
        format_text(tidy, strip_code=True, stats=stats)
        self.assertEqual(stats, [2, 1])

    def test_tabs(self):
        self.assertEqual(
            tsv_to_table("`item`\tqty\n`fig`\t2\n", strip_code=True),
            "| item | qty |\n| ---- | --- |\n| fig  | 2   |\n",
        )


class CommandLineStripCodeTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = directory.name

    def path(self, name, text):
        path = os.path.join(self.directory, name)
        with open(path, "wb") as handle:
            handle.write(text.encode("utf-8"))
        return path

    def test_backticks_are_removed_and_columns_realigned(self):
        result = run("--strip-code", stdin=TEXT.encode())
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout.decode(), STRIPPED)

    def test_without_the_flag_the_output_is_unchanged(self):
        result = run(stdin=TEXT.encode())
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout.decode(), format_text(TEXT))
        self.assertIn("`--check`", result.stdout.decode())

    def test_text_outside_tables_is_untouched(self):
        text = "Run `this`.\n\n" + TEXT + "\nand `that`\n"
        result = run("--strip-code", stdin=text.encode())
        self.assertEqual(
            result.stdout.decode(), "Run `this`.\n\n" + STRIPPED + "\nand `that`\n"
        )

    def test_takes_no_value(self):
        result = run("--strip-code=yes", stdin=TEXT.encode())
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, b"")

    def test_check(self):
        tidy = self.path("tidy.md", format_text(TEXT))
        self.assertEqual(run("--check", tidy).returncode, 0)
        self.assertEqual(run("--check", "--strip-code", tidy).returncode, 1)
        stripped = self.path("stripped.md", STRIPPED)
        self.assertEqual(run("--check", "--strip-code", stripped).returncode, 0)

    def test_check_diff(self):
        tidy = self.path("tidy.md", format_text(TEXT))
        result = run("--check", "--diff", "--strip-code", tidy)
        self.assertEqual(result.returncode, 1)
        self.assertIn("+| --check | exit 1 now |", result.stdout.decode())

    def test_write(self):
        path = self.path("notes.md", TEXT)
        result = run("--write", "--strip-code", path)
        self.assertEqual(result.returncode, 0)
        with open(path, encoding="utf-8", newline="") as handle:
            self.assertEqual(handle.read(), STRIPPED)

    def test_with_other_options(self):
        result = run(
            "--strip-code", "--sort", "1", "--header-case", "upper",
            "--drop-empty-rows", "--compact",
            stdin="|`n`|\n|-|\n|`10`|\n|` `|\n|9|\n".encode(),
        )
        self.assertEqual(result.returncode, 0)
        self.assertEqual(
            result.stdout.decode(), "| N |\n| --- |\n| 9 |\n| 10 |\n"
        )

    def test_with_tabs(self):
        result = run("--tabs", "--strip-code", stdin=b"`item`\tqty\n`fig`\t2\n")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(
            result.stdout.decode(),
            "| item | qty |\n| ---- | --- |\n| fig  | 2   |\n",
        )

    def test_help_lists_the_flag(self):
        self.assertIn("--strip-code", run("--help").stdout.decode())


if __name__ == "__main__":
    unittest.main()
