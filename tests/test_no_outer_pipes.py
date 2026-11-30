import os
import tempfile
import unittest

from mdtable.cli import format_text
from mdtable.format import format_table
from mdtable.tables import find_tables

from .test_cli import run

TABLE = ["|Item|Qty|", "|---|--:|", "|Watermelon|2|", "|Fig|12000|"]


def bare(lines, **options):
    return format_table(list(lines), outer_pipes=False, **options)


class FormatTableNoOuterPipesTest(unittest.TestCase):
    def assertStable(self, rows, **options):
        """rows are found as one table and format to themselves again."""
        self.assertEqual(find_tables(rows), [(0, len(rows))])
        self.assertEqual(bare(rows, **options), rows)

    def test_rows_lose_their_outer_pipes(self):
        rows = bare(TABLE)
        self.assertEqual(
            rows,
            [
                "Item       |   Qty",
                "---------- | ----:",
                "Watermelon |     2",
                "Fig        | 12000",
            ],
        )
        self.assertStable(rows)

    def test_no_trailing_spaces(self):
        rows = bare(["|a|b|", "|-|-|", "|x|long cell|", "|y|z|"])
        self.assertEqual(
            rows, ["a   | b", "--- | ---------", "x   | long cell", "y   | z"]
        )
        self.assertStable(rows)

    def test_default_keeps_outer_pipes(self):
        expected = [
            "| Item       |   Qty |",
            "| ---------- | ----: |",
            "| Watermelon |     2 |",
            "| Fig        | 12000 |",
        ]
        self.assertEqual(format_table(list(TABLE)), expected)
        self.assertEqual(format_table(list(TABLE), outer_pipes=True), expected)

    def test_bare_table_gets_its_pipes_back_by_default(self):
        self.assertEqual(format_table(bare(TABLE)), format_table(list(TABLE)))

    def test_one_column_table_keeps_leading_pipe(self):
        rows = bare(["|a|", "|-|", "|long|"])
        self.assertEqual(rows, ["| a", "| ----", "| long"])
        self.assertStable(rows)

    def test_one_column_table_with_empty_cell(self):
        rows = bare(["|a|", "|-|", "|x|", "||"])
        self.assertEqual(rows, ["| a   |", "| --- |", "| x   |", "|     |"])
        self.assertEqual(bare(rows), rows)

    def test_empty_first_cell_keeps_leading_pipes(self):
        rows = bare(["|a|b|", "|-|-|", "||1|", "|x|2|"])
        self.assertEqual(rows, ["| a   | b", "| --- | ---", "|     | 1", "| x   | 2"])
        self.assertStable(rows)

    def test_empty_last_cell_keeps_trailing_pipes(self):
        rows = bare(["|a|b|", "|-|-|", "|x||", "|y|2|"])
        self.assertEqual(rows, ["a   | b   |", "--- | --- |", "x   |     |", "y   | 2   |"])
        self.assertStable(rows)

    def test_short_row_keeps_trailing_pipes(self):
        rows = bare(["|a|b|", "|-|-|", "|x|"])
        self.assertEqual(rows, ["a   | b   |", "--- | --- |", "x   |     |"])
        self.assertStable(rows)

    def test_empty_header_cells(self):
        rows = bare(["||b||", "|-|-|-|", "|1|2|3|"])
        self.assertEqual(rows, ["|     | b   |     |", "| --- | --- | --- |", "| 1   | 2   | 3   |"])
        self.assertStable(rows)

    def assertReadsBack(self, lines, **options):
        """The bare form is one stable table that gets its pipes back."""
        rows = bare(lines, **options)
        self.assertStable(rows, **options)
        self.assertEqual(
            format_table(list(rows), **options), format_table(list(lines), **options)
        )
        return rows

    def test_first_cell_of_other_whitespace_keeps_leading_pipes(self):
        for space in (" ", "　", " ", "\x0b"):
            for lines in (
                [f"|{space}|Qty|", "|-|-:|", "|Fig|12000|"],
                ["|Item|Qty|", "|-|-:|", f"|{space}|12000|"],
                [f"|{space}x|Qty|", "|-|-:|", "|Fig|12000|"],
            ):
                with self.subTest(space=space, lines=lines):
                    rows = self.assertReadsBack(lines)
                    self.assertTrue(all(row.startswith("| ") for row in rows))
                    self.assertFalse(any(row.endswith("|") for row in rows))

    def test_last_cell_of_other_whitespace_keeps_trailing_pipes(self):
        for space in (" ", "　", " ", "\x0b"):
            for lines in (
                [f"|a|{space}|", "|-|-|", "|Fig|12000|"],
                ["|a|b|", "|-|-|", f"|Fig|{space}|"],
                [f"|a|b{space}|", "|-|-|", "|Fig|12000|"],
            ):
                with self.subTest(space=space, lines=lines):
                    rows = self.assertReadsBack(lines)
                    self.assertTrue(all(row.endswith(" |") for row in rows))
                    self.assertFalse(any(row.startswith("|") for row in rows))

    def test_other_whitespace_cells_with_compact_and_align(self):
        lines = ["| |Qty| |", "|-|-:|-|", "|Fig|12000|x|"]
        for options in ({"compact": True}, {"align": ["center", "left", "right"]}):
            with self.subTest(options=options):
                rows = self.assertReadsBack(lines, **options)
                self.assertTrue(all(row.startswith("| ") for row in rows))
                self.assertTrue(all(row.endswith(" |") for row in rows))

    def test_whitespace_inside_a_cell_needs_no_pipe(self):
        rows = bare(["|a b|c d|", "|-|-|", "|x|y|"])
        self.assertEqual(rows, ["a b | c d", "--- | ---", "x   | y"])
        self.assertStable(rows)

    def test_first_column_padded_on_the_left_keeps_leading_pipes(self):
        rows = bare(["|n|b|", "|-:|-|", "|12345678|x|"])
        self.assertEqual(rows, ["|        n | b", "| -------: | ---", "| 12345678 | x"])
        self.assertStable(rows)

    def test_right_aligned_first_column_without_padding(self):
        rows = bare(["|abcd|b|", "|-:|-|", "|wxyz|x|"])
        self.assertEqual(rows, ["abcd | b", "---: | ---", "wxyz | x"])
        self.assertStable(rows)

    def test_first_cell_that_starts_a_block_keeps_leading_pipes(self):
        for cell in ("- item", "# title", "> quote", "1. one", "```", "<div>", "+", "[a]: b"):
            with self.subTest(cell=cell):
                rows = bare(["|a|b|", "|-|-|", f"|{cell}|x|"])
                self.assertTrue(all(row.startswith("| ") for row in rows))
                self.assertFalse(any(row.endswith("|") for row in rows))
                self.assertEqual(bare(rows), rows)

    def test_first_cell_that_only_looks_like_a_block(self):
        for cell in ("-1", "*bold*", "#1", "1.5", "`code`", "[link](x)"):
            with self.subTest(cell=cell):
                rows = bare(["|a|b|", "|-|-|", f"|{cell}|x|"])
                self.assertFalse(any(row.startswith("|") for row in rows))
                self.assertStable(rows)

    def test_escaped_pipes_stay_in_their_cells(self):
        rows = bare(["|a|b|", "|-|-|", r"|x \| y|z \||"])
        self.assertEqual(rows, [r"a      | b", r"------ | ----", r"x \| y | z \|"])
        self.assertStable(rows)

    def test_table_without_body(self):
        self.assertEqual(bare(["|a|b|", "|-|-:|"]), ["a   |    b", "--- | ---:"])

    def test_with_align(self):
        rows = bare(TABLE, align=["left", "center"])
        self.assertEqual(
            rows,
            [
                "Item       |  Qty",
                ":--------- | :---:",
                "Watermelon |   2",
                "Fig        | 12000",
            ],
        )
        self.assertStable(rows)

    def test_with_max_width(self):
        rows = bare(TABLE, max_width=5)
        self.assertEqual(
            rows, ["Item  |   Qty", "----- | ----:", "Wate… |     2", "Fig   | 12000"]
        )
        self.assertStable(rows, max_width=5)

    def test_with_min_width(self):
        rows = bare(["|a|b|", "|-|-|", "|x|y|"], min_width=5)
        self.assertEqual(rows, ["a     | b", "----- | -----", "x     | y"])
        self.assertStable(rows, min_width=5)

    def test_with_compact(self):
        rows = bare(TABLE, compact=True)
        self.assertEqual(
            rows, ["Item | Qty", "--- | --:", "Watermelon | 2", "Fig | 12000"]
        )
        self.assertStable(rows, compact=True)

    def test_with_compact_and_empty_cells(self):
        rows = bare(["|a|b|", "|-|-|", "||1|", "|x||"], compact=True)
        self.assertEqual(rows, ["| a | b |", "| --- | --- |", "|  | 1 |", "| x |  |"])
        self.assertStable(rows, compact=True)

    def test_with_sort_and_header_case(self):
        rows = bare(TABLE, sort=1, header_case="upper")
        self.assertEqual(
            rows,
            [
                "ITEM       |   QTY",
                "---------- | ----:",
                "Fig        | 12000",
                "Watermelon |     2",
            ],
        )
        self.assertStable(rows, sort=1, header_case="upper")

    def test_wide_characters(self):
        rows = bare(["|City|n|", "|-|-|", "|東京|1|"])
        self.assertEqual(rows, ["City | n", "---- | ---", "東京 | 1"])
        self.assertStable(rows)


class FormatTextNoOuterPipesTest(unittest.TestCase):
    def test_text_around_the_table_is_untouched(self):
        text = "# T\r\n\r\n|a|b|\r\n|-|-|\r\n|1|2|\r\n\r\nafter | text\r\n"
        result = format_text(text, outer_pipes=False)
        self.assertEqual(
            result, "# T\r\n\r\na   | b\r\n--- | ---\r\n1   | 2\r\n\r\nafter | text\r\n"
        )
        self.assertEqual(format_text(result, outer_pipes=False), result)

    def test_indented_table_keeps_its_indent(self):
        text = "- item\n\n  |a|b|\n  |-|-|\n  |1|2|\n"
        result = format_text(text, outer_pipes=False)
        self.assertEqual(result, "- item\n\n  a   | b\n  --- | ---\n  1   | 2\n")
        self.assertEqual(format_text(result, outer_pipes=False), result)

    def test_default_is_unchanged(self):
        text = "|a|b|\n|-|-|\n|1|2|\n"
        self.assertEqual(format_text(text), format_text(text, outer_pipes=True))
        self.assertEqual(format_text(text), "| a   | b   |\n| --- | --- |\n| 1   | 2   |\n")


MESSY = b"# Title\n\n|a|b|\n|-|-:|\n|long cell|1|\n\nafter\n"
BARE = b"# Title\n\na         |    b\n--------- | ---:\nlong cell |    1\n\nafter\n"


class CommandLineNoOuterPipesTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = directory.name

    def path(self, data):
        path = os.path.join(self.directory, "notes.md")
        with open(path, "wb") as handle:
            handle.write(data)
        return path

    def test_stdin_to_stdout(self):
        result = run("--no-outer-pipes", stdin=MESSY)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout, BARE)

    def test_running_twice_changes_nothing(self):
        result = run("--no-outer-pipes", stdin=BARE)
        self.assertEqual(result.stdout, BARE)

    def test_without_the_flag_pipes_are_written(self):
        result = run(stdin=BARE)
        self.assertEqual(
            result.stdout,
            b"# Title\n\n| a         |    b |\n| --------- | ---: |\n"
            b"| long cell |    1 |\n\nafter\n",
        )

    def test_check_agrees_with_the_output(self):
        self.assertEqual(run("--check", "--no-outer-pipes", self.path(BARE)).returncode, 0)
        self.assertEqual(run("--check", self.path(BARE)).returncode, 1)
        piped = run(stdin=MESSY).stdout
        result = run("--check", "--no-outer-pipes", self.path(piped))
        self.assertEqual(result.returncode, 1)
        self.assertIn(b"is not formatted", result.stderr)

    def test_check_diff(self):
        result = run("--check", "--diff", "--no-outer-pipes", stdin=MESSY)
        self.assertEqual(result.returncode, 1)
        self.assertIn(b"+long cell |    1\n", result.stdout)

    def test_write(self):
        path = self.path(MESSY)
        result = run("--write", "--no-outer-pipes", path)
        self.assertEqual(result.returncode, 0)
        with open(path, "rb") as handle:
            self.assertEqual(handle.read(), BARE)
        self.assertEqual(run("--write", "--no-outer-pipes", path).stdout, b"")

    def test_with_align_and_max_width(self):
        result = run(
            "--no-outer-pipes", "--align", "left,left", "--max-width", "4", stdin=MESSY
        )
        self.assertEqual(
            result.stdout, b"# Title\n\na    | b\n:--- | :---\nlon\xe2\x80\xa6 | 1\n\nafter\n"
        )
        again = run(
            "--no-outer-pipes", "--align", "left,left", "--max-width", "4",
            stdin=result.stdout,
        )
        self.assertEqual(again.stdout, result.stdout)

    def test_one_column_table(self):
        result = run("--no-outer-pipes", stdin=b"|a|\n|-|\n|x|\n")
        self.assertEqual(result.stdout, b"| a\n| ---\n| x\n")
        self.assertEqual(run("--check", "--no-outer-pipes", stdin=result.stdout).returncode, 0)

    def test_non_breaking_space_header_cell(self):
        piped = "| |Qty|\n|-|-:|\n|Fig|12000|\n".encode()
        result = run("--no-outer-pipes", stdin=piped)
        self.assertEqual(
            result.stdout,
            "|     |   Qty\n| --- | ----:\n| Fig | 12000\n".encode(),
        )
        self.assertEqual(run("--no-outer-pipes", stdin=result.stdout).stdout, result.stdout)
        self.assertEqual(run("--check", "--no-outer-pipes", stdin=result.stdout).returncode, 0)
        self.assertEqual(run("--check", stdin=result.stdout).returncode, 1)
        self.assertEqual(run(stdin=result.stdout).stdout, run(stdin=piped).stdout)

    def test_with_strip(self):
        piped = "|\u00a0|Qty|\n|-|-:|\n|\u00a0Fig\u00a0|12000\u3000|\n".encode()
        result = run("--no-outer-pipes", "--strip", stdin=piped)
        self.assertEqual(result.stdout, b"|     |   Qty\n| --- | ----:\n| Fig | 12000\n")
        again = run("--check", "--no-outer-pipes", "--strip", stdin=result.stdout)
        self.assertEqual(again.returncode, 0)

    def test_with_tabs(self):
        result = run("--tabs", "--no-outer-pipes", stdin=b"a\tb\nlong cell\t1\n")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout, b"a         | b\n--------- | ---\nlong cell | 1\n")

    def test_help_names_the_option(self):
        self.assertIn(b"--no-outer-pipes", run("--help").stdout)


if __name__ == "__main__":
    unittest.main()
