import os
import subprocess
import sys
import tempfile
import unittest

from mdtable.tsv import escape_cell, tsv_to_table

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

TSV = "Item\tQty\tNote\nWatermelon\t2\tred|green\nFig\t12000\n"
TABLE = (
    "| Item       | Qty   | Note       |\n"
    "| ---------- | ----- | ---------- |\n"
    "| Watermelon | 2     | red\\|green |\n"
    "| Fig        | 12000 |            |\n"
)


def run(*args, stdin=None):
    return subprocess.run(
        [sys.executable, "-m", "mdtable", *args],
        input=stdin,
        capture_output=True,
        cwd=ROOT,
    )


class ConversionTest(unittest.TestCase):
    def test_first_line_is_header_and_short_rows_are_padded(self):
        self.assertEqual(tsv_to_table(TSV), TABLE)

    def test_single_column(self):
        self.assertEqual(tsv_to_table("a\nbb\n"), "| a   |\n| --- |\n| bb  |\n")

    def test_header_only(self):
        self.assertEqual(tsv_to_table("a\tb\n"), "| a   | b   |\n| --- | --- |\n")

    def test_empty_cells_are_kept(self):
        self.assertEqual(
            tsv_to_table("a\t\tc\n\t\t\n"),
            "| a   |     | c   |\n| --- | --- | --- |\n|     |     |     |\n",
        )

    def test_pipe_is_escaped(self):
        self.assertEqual(escape_cell("a|b||"), "a\\|b\\|\\|")

    def test_backslashes_before_a_pipe_are_doubled(self):
        self.assertEqual(escape_cell("a\\|b"), "a\\\\\\|b")
        self.assertEqual(escape_cell("C:\\dir"), "C:\\dir")
        # The cell stays one cell.
        self.assertEqual(
            tsv_to_table("a\\|b\tc\n"),
            "| a\\\\\\|b | c   |\n| ------ | --- |\n",
        )

    def test_trailing_backslash_does_not_join_cells(self):
        self.assertEqual(
            tsv_to_table("a\\\tb\n"), "| a\\  | b   |\n| --- | --- |\n"
        )

    def test_crlf_is_kept(self):
        self.assertEqual(
            tsv_to_table("a\tb\r\nc\td\r\n"),
            "| a   | b   |\r\n| --- | --- |\r\n| c   | d   |\r\n",
        )

    def test_missing_final_newline(self):
        self.assertEqual(tsv_to_table(TSV[:-1]), TABLE)
        self.assertEqual(
            tsv_to_table("a\r\nb"), "| a   |\r\n| --- |\r\n| b   |\r\n"
        )
        self.assertEqual(tsv_to_table("a"), "| a   |\n| --- |\n")

    def test_blank_lines_are_skipped(self):
        self.assertEqual(
            tsv_to_table("\n  \nItem\tQty\tNote\n\r\n\nWatermelon\t2\tred|green\n\nFig\t12000\n\n"),
            TABLE,
        )

    def test_empty_input(self):
        for text in ("", "\n", "\r\n \n"):
            self.assertEqual(tsv_to_table(text), "")

    def test_byte_order_mark_is_dropped(self):
        self.assertEqual(tsv_to_table("\ufeffa\n"), "| a   |\n| --- |\n")

    def test_row_longer_than_header(self):
        with self.assertRaises(ValueError) as caught:
            tsv_to_table("a\tb\n\n1\t2\n1\t2\t3\n")
        self.assertEqual(
            str(caught.exception),
            "line 4: table row has 3 cells, but the header has only 2",
        )

    def test_wide_characters_line_up(self):
        self.assertEqual(
            tsv_to_table("City\tN\n東京\t14\n"),
            "| City | N   |\n| ---- | --- |\n| 東京 | 14  |\n",
        )

    def test_options_are_passed_on(self):
        self.assertEqual(
            tsv_to_table(TSV, ["left", "right"], max_width=6, header_case="upper"),
            "| ITEM   |   QTY | NOTE   |\n"
            "| :----- | ----: | ------ |\n"
            "| Water… |     2 | red\\|… |\n"
            "| Fig    | 12000 |        |\n",
        )
        self.assertEqual(
            tsv_to_table("a\tb\nx\t2\ny\t10\n", sort=2, reverse=True, compact=True),
            "| a | b |\n| --- | --- |\n| y | 10 |\n| x | 2 |\n",
        )


class CommandLineTest(unittest.TestCase):
    def test_stdin(self):
        result = run("--tabs", stdin=TSV.encode())
        self.assertEqual(
            (result.stdout, result.stderr, result.returncode),
            (TABLE.encode(), b"", 0),
        )

    def test_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "data.tsv")
            with open(path, "wb") as handle:
                handle.write(TSV.encode())
            result = run("--tabs", path)
            self.assertEqual((result.stdout, result.returncode), (TABLE.encode(), 0))
            with open(path, "rb") as handle:
                self.assertEqual(handle.read(), TSV.encode())

    def test_crlf(self):
        result = run("--tabs", stdin=b"a\tb\r\nc\td")
        self.assertEqual(
            result.stdout, b"| a   | b   |\r\n| --- | --- |\r\n| c   | d   |\r\n"
        )

    def test_empty_input(self):
        result = run("--tabs", stdin=b"")
        self.assertEqual((result.stdout, result.stderr, result.returncode), (b"", b"", 0))

    def test_align_and_max_width(self):
        result = run("--tabs", "--align", "right,center", "--max-width", "6", stdin=TSV.encode())
        self.assertEqual(result.returncode, 0)
        self.assertEqual(
            result.stdout.decode(),
            "|   Item |  Qty  | Note   |\n"
            "| -----: | :---: | ------ |\n"
            "| Water… |   2   | red\\|… |\n"
            "|    Fig | 12000 |        |\n",
        )

    def test_long_row_exits_2(self):
        result = run("--tabs", stdin=b"a\tb\n1\t2\t3\n")
        self.assertEqual(result.stdout, b"")
        self.assertEqual(
            result.stderr.decode(),
            "mdtable: stdin: line 2: table row has 3 cells, "
            "but the header has only 2\n",
        )
        self.assertEqual(result.returncode, 2)

    def test_refused_with_check_and_write(self):
        for args in (["--check"], ["--write", "x.tsv"], ["--check", "--diff"]):
            result = run("--tabs", *args, stdin=b"a\n")
            self.assertEqual(result.returncode, 2)
            self.assertEqual(result.stdout, b"")
            self.assertIn(
                b"--tabs cannot be combined with --check or --write", result.stderr
            )

    def test_without_the_flag_tabs_are_not_a_table(self):
        result = run(stdin=TSV.encode())
        self.assertEqual((result.stdout, result.returncode), (TSV.encode(), 0))

    def test_output_is_already_formatted(self):
        table = run("--tabs", stdin=TSV.encode()).stdout
        self.assertEqual(run("--check", stdin=table).returncode, 0)

    def test_help_mentions_tabs(self):
        self.assertIn(b"--tabs", run("--help").stdout)


if __name__ == "__main__":
    unittest.main()
