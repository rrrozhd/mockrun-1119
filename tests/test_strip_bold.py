import os
import tempfile
import unittest

from mdtable.cli import format_text
from mdtable.format import format_table, is_empty_row, strip_bold
from mdtable.tsv import tsv_to_table

from .test_cli import run

TABLE = ["|**Item**|Qty|", "|---|--:|", "|**Fig** jam|2|", "|`a**b**`|**12**|"]
TEXT = "\n".join(TABLE) + "\n"
STRIPPED = (
    "| Item     |  Qty |\n"
    "| -------- | ---: |\n"
    "| Fig jam  |    2 |\n"
    "| `a**b**` |   12 |\n"
)


class StripBoldTest(unittest.TestCase):
    def test_markers_go_and_the_text_stays(self):
        self.assertEqual(strip_bold("**foo**"), "foo")
        self.assertEqual(strip_bold("a **b c** d **e**"), "a b c d e")
        self.assertEqual(strip_bold("a**b**c"), "abc")

    def test_cell_without_bold_is_unchanged(self):
        for cell in ("", "plain", "*em*", "a * b", "_x_", "__x__", "a | b"):
            with self.subTest(cell=cell):
                self.assertEqual(strip_bold(cell), cell)

    def test_emphasis_inside_or_around_is_kept(self):
        self.assertEqual(strip_bold("***a***"), "*a*")
        self.assertEqual(strip_bold("**a *b* c**"), "a *b* c")
        self.assertEqual(strip_bold("*a **b** c*"), "*a b c*")

    def test_longer_runs(self):
        self.assertEqual(strip_bold("****a****"), "a")
        self.assertEqual(strip_bold("****a**b**"), "ab")
        self.assertEqual(strip_bold("**a***"), "a*")

    def test_markers_that_close_nothing_are_kept(self):
        for cell in ("**a", "a**", "**", "****", "2 ** 3", "** a **", "**a **"):
            with self.subTest(cell=cell):
                self.assertEqual(strip_bold(cell), cell)

    def test_marker_with_a_space_is_skipped_for_the_next(self):
        self.assertEqual(strip_bold("**a ** b**"), "a ** b")
        self.assertEqual(strip_bold("** **a**"), "** a")

    def test_escaped_asterisks_are_kept(self):
        self.assertEqual(strip_bold("\\**a**"), "\\**a**")
        self.assertEqual(strip_bold("\\*\\*a\\*\\*"), "\\*\\*a\\*\\*")
        self.assertEqual(strip_bold("**a\\***"), "a\\*")
        self.assertEqual(strip_bold("\\\\**a**"), "\\\\a")

    def test_code_spans_are_left_alone(self):
        self.assertEqual(strip_bold("`**a**`"), "`**a**`")
        self.assertEqual(strip_bold("**x** `**a**` **y**"), "x `**a**` y")
        self.assertEqual(strip_bold("``a`**b**``"), "``a`**b**``")
        self.assertEqual(strip_bold("**a `**` b**"), "a `**` b")
        self.assertEqual(strip_bold("**`a`**"), "`a`")

    def test_unclosed_backtick_hides_nothing(self):
        self.assertEqual(strip_bold("` **a**"), "` a")

    def test_other_scripts(self):
        self.assertEqual(strip_bold("**東京** é **🗼**"), "東京 é 🗼")

    def test_result_has_no_bold_left(self):
        for cell in ("****a**b**", "**a ** b**", "***a***", "**a** **b"):
            with self.subTest(cell=cell):
                once = strip_bold(cell)
                self.assertEqual(strip_bold(once), once)


class FormatTableStripBoldTest(unittest.TestCase):
    def test_header_and_body(self):
        self.assertEqual(
            format_table(list(TABLE), strip_bold=True), STRIPPED.splitlines()
        )

    def test_default_is_off(self):
        self.assertEqual(
            format_table(list(TABLE)), format_table(list(TABLE), strip_bold=False)
        )
        self.assertEqual(format_table(list(TABLE))[0], "| **Item**    |    Qty |")

    def test_columns_are_as_wide_as_the_stripped_cells(self):
        self.assertEqual(
            format_table(["|**東京**|", "|-|", "|ab|"], strip_bold=True),
            ["| 東京 |", "| ---- |", "| ab   |"],
        )

    def test_idempotent(self):
        rows = format_table(list(TABLE), strip_bold=True)
        self.assertEqual(format_table(rows, strip_bold=True), rows)

    def test_sort_sees_the_stripped_cells(self):
        self.assertEqual(
            format_table(["|n|", "|-|", "|**10**|", "|9|"], strip_bold=True, sort=1)[
                2:
            ],
            ["| 9   |", "| 10  |"],
        )

    def test_max_width_and_truncate_see_the_stripped_cells(self):
        lines = ["|a|", "|-|", "|**abcd**|"]
        self.assertEqual(
            format_table(list(lines), strip_bold=True, max_width=4)[2], "| abcd |"
        )
        self.assertEqual(
            format_table(list(lines), strip_bold=True, truncate=4)[2], "| abcd |"
        )

    def test_before_strip_code(self):
        self.assertEqual(
            format_table(
                ["|a|", "|-|", "|`**x**` **y**|"], strip_bold=True, strip_code=True
            )[2],
            "| **x** y |",
        )

    def test_with_header_case_compact_columns_and_number_rows(self):
        self.assertEqual(
            format_table(
                list(TABLE),
                strip_bold=True,
                header_case="upper",
                compact=True,
                columns=[2, 1],
                number_rows=True,
            ),
            [
                "| # | QTY | ITEM |",
                "| --- | --: | --- |",
                "| 1 | 2 | Fig jam |",
                "| 2 | 12 | `a**b**` |",
            ],
        )

    def test_with_transpose_and_no_outer_pipes(self):
        self.assertEqual(
            format_table(
                ["|**k**|**v**|", "|-|-|", "|**a**|**b**|"],
                strip_bold=True,
                transpose=True,
                outer_pipes=False,
            ),
            ["k   | a", "--- | ---", "v   | b"],
        )

    def test_row_emptied_with_strip_code_is_dropped(self):
        self.assertEqual(
            format_table(
                ["|a|", "|-|", "|**` `**|", "|**x**|"],
                strip_bold=True,
                strip_code=True,
                drop_empty_rows=True,
            ),
            ["| a   |", "| --- |", "| x   |"],
        )

    def test_is_empty_row(self):
        self.assertFalse(is_empty_row("|**` `**|", strip_code=True))
        self.assertTrue(is_empty_row("|**` `**|", strip_code=True, strip_bold=True))
        self.assertFalse(is_empty_row("|**x**|", strip_bold=True))


class FormatTextStripBoldTest(unittest.TestCase):
    def test_text_outside_tables_is_untouched(self):
        text = (
            "Use **mdtable** here.\n\n" + TEXT + "\n```\n|**a**|\n|-|\n```\n"
            "\n  |**ef**|\n  |-|\n  |**gh**|\n"
        )
        self.assertEqual(
            format_text(text, strip_bold=True),
            "Use **mdtable** here.\n\n" + STRIPPED + "\n```\n|**a**|\n|-|\n```\n"
            "\n  | ef  |\n  | --- |\n  | gh  |\n",
        )

    def test_without_it_the_output_is_as_before(self):
        self.assertEqual(format_text(TEXT, strip_bold=False), format_text(TEXT))
        self.assertEqual(
            format_text(TEXT).splitlines()[2], "| **Fig** jam |      2 |"
        )

    def test_line_endings_are_kept(self):
        self.assertEqual(
            format_text("|**a**|\r\n|-|\r\n|**b**|", strip_bold=True),
            "| a   |\r\n| --- |\r\n| b   |",
        )

    def test_dropped_row_goes_with_its_line_ending(self):
        self.assertEqual(
            format_text(
                "|a|\n|-|\n|**` `**|\r\n|**x**|\nend\n",
                strip_bold=True,
                strip_code=True,
                drop_empty_rows=True,
            ),
            "| a   |\n| --- |\n| x   |\nend\n",
        )

    def test_stats_count_a_table_it_changes(self):
        tidy = format_text("|a|\n|-|\n|**b**|\n")
        stats = [0, 0]
        format_text(tidy, stats=stats)
        self.assertEqual(stats, [1, 0])
        format_text(tidy, strip_bold=True, stats=stats)
        self.assertEqual(stats, [2, 1])

    def test_tabs(self):
        self.assertEqual(
            tsv_to_table("**item**\tqty\n**fig**\t2\n", strip_bold=True),
            "| item | qty |\n| ---- | --- |\n| fig  | 2   |\n",
        )


class CommandLineStripBoldTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = directory.name

    def path(self, name, text):
        path = os.path.join(self.directory, name)
        with open(path, "wb") as handle:
            handle.write(text.encode("utf-8"))
        return path

    def test_markers_are_removed_and_columns_realigned(self):
        result = run("--strip-bold", stdin=TEXT.encode())
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout.decode(), STRIPPED)

    def test_without_the_flag_the_output_is_unchanged(self):
        result = run(stdin=TEXT.encode())
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout.decode(), format_text(TEXT))
        self.assertIn("**Fig** jam", result.stdout.decode())

    def test_text_outside_tables_is_untouched(self):
        text = "Run **this**.\n\n" + TEXT + "\nand **that**\n"
        result = run("--strip-bold", stdin=text.encode())
        self.assertEqual(
            result.stdout.decode(),
            "Run **this**.\n\n" + STRIPPED + "\nand **that**\n",
        )

    def test_takes_no_value(self):
        result = run("--strip-bold=yes", stdin=TEXT.encode())
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, b"")

    def test_check(self):
        tidy = self.path("tidy.md", format_text(TEXT))
        self.assertEqual(run("--check", tidy).returncode, 0)
        self.assertEqual(run("--check", "--strip-bold", tidy).returncode, 1)
        stripped = self.path("stripped.md", STRIPPED)
        self.assertEqual(run("--check", "--strip-bold", stripped).returncode, 0)

    def test_check_diff(self):
        tidy = self.path("tidy.md", format_text(TEXT))
        result = run("--check", "--diff", "--strip-bold", tidy)
        self.assertEqual(result.returncode, 1)
        self.assertIn("+| Fig jam  |    2 |", result.stdout.decode())

    def test_write(self):
        path = self.path("notes.md", TEXT)
        result = run("--write", "--strip-bold", path)
        self.assertEqual(result.returncode, 0)
        with open(path, encoding="utf-8", newline="") as handle:
            self.assertEqual(handle.read(), STRIPPED)

    def test_with_other_options(self):
        result = run(
            "--strip-bold", "--strip-code", "--sort", "1", "--header-case",
            "upper", "--drop-empty-rows", "--compact",
            stdin="|**n**|\n|-|\n|**10**|\n|**` `**|\n|9|\n".encode(),
        )
        self.assertEqual(result.returncode, 0)
        self.assertEqual(
            result.stdout.decode(), "| N |\n| --- |\n| 9 |\n| 10 |\n"
        )

    def test_with_tabs(self):
        result = run("--tabs", "--strip-bold", stdin=b"**item**\tqty\n**fig**\t2\n")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(
            result.stdout.decode(),
            "| item | qty |\n| ---- | --- |\n| fig  | 2   |\n",
        )

    def test_help_lists_the_flag(self):
        self.assertIn("--strip-bold", run("--help").stdout.decode())


if __name__ == "__main__":
    unittest.main()
