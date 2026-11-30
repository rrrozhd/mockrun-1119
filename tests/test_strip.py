import os
import re
import tempfile
import unittest

from mdtable.cli import format_text
from mdtable.format import format_table
from mdtable.tsv import tsv_to_table

from .test_cli import run
from .test_readme import read_readme

NBSP = " "
IDEOGRAPHIC = "　"
THIN = " "

TABLE = [
    "| Item | Qty |",
    "|---|--:|",
    f"| {NBSP}Fig{NBSP} | 12000{IDEOGRAPHIC} |",
    "| Watermelon | 2 |",
]
STRIPPED = [
    "| Item       |   Qty |",
    "| ---------- | ----: |",
    "| Fig        | 12000 |",
    "| Watermelon |     2 |",
]
TEXT = "# Stock\n\n" + "\n".join(TABLE) + "\n\nafter\n"
STRIPPED_TEXT = "# Stock\n\n" + "\n".join(STRIPPED) + "\n\nafter\n"


class FormatTableStripTest(unittest.TestCase):
    def test_white_space_at_cell_ends_is_removed(self):
        self.assertEqual(format_table(list(TABLE), strip=True), STRIPPED)

    def test_without_strip_output_is_unchanged(self):
        kept = [
            "| Item       |     Qty |",
            "| ---------- | ------: |",
            f"| {NBSP}Fig{NBSP}      | 12000{IDEOGRAPHIC} |",
            "| Watermelon |       2 |",
        ]
        self.assertEqual(format_table(list(TABLE)), kept)
        self.assertEqual(format_table(list(TABLE), strip=False), kept)

    def test_header_cells_are_stripped_too(self):
        self.assertEqual(
            format_table([f"|{THIN}a{THIN}|b|", "|-|-|", "|1|2|"], strip=True),
            ["| a   | b   |", "| --- | --- |", "| 1   | 2   |"],
        )

    def test_spaces_inside_a_cell_are_kept(self):
        self.assertEqual(
            format_table(
                [f"|{NBSP}a  b{NBSP}c{NBSP}|", "|-|", "|1|"], strip=True
            ),
            [f"| a  b{NBSP}c |", "| ------ |", "| 1      |"],
        )

    def test_cell_of_only_white_space_becomes_empty(self):
        self.assertEqual(
            format_table(["|a|b|", "|-|-|", f"|{NBSP}{IDEOGRAPHIC}|2|"], strip=True),
            ["| a   | b   |", "| --- | --- |", "|     | 2   |"],
        )

    def test_zero_width_characters_are_kept(self):
        self.assertEqual(
            format_table(["|a|", "|-|", "|​x​|"], strip=True),
            ["| a   |", "| --- |", "| ​x​   |"],
        )

    def test_plain_table_is_formatted_as_without_strip(self):
        plain = ["| a | b |", "|:-:|--:|", "|  long cell\t| 1 |", "| x |"]
        self.assertEqual(format_table(list(plain), strip=True), format_table(plain))

    def test_stripped_output_is_stable(self):
        self.assertEqual(format_table(list(STRIPPED), strip=True), STRIPPED)

    def test_width_is_counted_after_stripping(self):
        # Without strip the ideographic space makes the column two wider.
        self.assertEqual(
            format_table(["|a|", "|-|", f"|xyz{IDEOGRAPHIC}|"], strip=True),
            ["| a   |", "| --- |", "| xyz |"],
        )

    def test_with_align(self):
        self.assertEqual(
            format_table(list(TABLE), ["right", "center"], strip=True),
            [
                "|       Item |  Qty  |",
                "| ---------: | :---: |",
                "|        Fig | 12000 |",
                "| Watermelon |   2   |",
            ],
        )

    def test_with_max_width_strips_before_cutting(self):
        self.assertEqual(
            format_table(
                ["|a|", "|-|", f"|{NBSP}{NBSP}abcde{NBSP}|", f"|{NBSP}abcdef|"],
                strip=True,
                max_width=5,
            ),
            ["| a     |", "| ----- |", "| abcde |", "| abcd… |"],
        )

    def test_with_min_width(self):
        self.assertEqual(
            format_table(["|a|", "|-|", f"|{NBSP}x{NBSP}|"], strip=True, min_width=5),
            ["| a     |", "| ----- |", "| x     |"],
        )

    def test_with_sort_orders_stripped_cells(self):
        rows = ["|n|", "|-|", f"|{NBSP}10|", "|9|", f"|{NBSP}b|", "|a|"]
        self.assertEqual(
            format_table(rows[:4], strip=True, sort=1),
            ["| n   |", "| --- |", "| 9   |", "| 10  |"],
        )
        self.assertEqual(
            format_table(rows[:2] + rows[4:], strip=True, sort=1, reverse=True),
            ["| n   |", "| --- |", "| b   |", "| a   |"],
        )

    def test_with_header_case_and_compact(self):
        self.assertEqual(
            format_table(
                [f"|{NBSP}item|", "|-|", f"|fig{NBSP}|"],
                strip=True,
                header_case="upper",
                compact=True,
            ),
            ["| ITEM |", "| --- |", "| fig |"],
        )


class FormatTextStripTest(unittest.TestCase):
    def test_tables_are_stripped_and_the_rest_untouched(self):
        text = f"{NBSP}keep{NBSP}\n\n" + TEXT
        self.assertEqual(
            format_text(text, strip=True), f"{NBSP}keep{NBSP}\n\n" + STRIPPED_TEXT
        )

    def test_default_is_off(self):
        self.assertEqual(format_text(TEXT), format_text(TEXT, strip=False))
        self.assertNotEqual(format_text(TEXT), STRIPPED_TEXT)

    def test_table_in_code_block_is_left_alone(self):
        text = "```\n" + "\n".join(TABLE) + "\n```\n"
        self.assertEqual(format_text(text, strip=True), text)

    def test_tabs_take_strip(self):
        self.assertEqual(
            tsv_to_table(f"a\tb\n{NBSP}x{NBSP}\t1\n", strip=True),
            "| a   | b   |\n| --- | --- |\n| x   | 1   |\n",
        )

    def test_readme_example(self):
        before, after = re.search(
            r"With `--strip`, this\ntable.*?```markdown\n(.*?)```\n\nbecomes\n\n"
            r"```markdown\n(.*?)```",
            read_readme(),
            re.DOTALL,
        ).groups()
        self.assertIn(NBSP + "Fig" + NBSP, before)
        self.assertIn("12000" + IDEOGRAPHIC, before)
        self.assertEqual(format_text(before, strip=True), after)


class CommandLineStripTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = os.path.join(directory.name, "notes.md")

    def save(self, text):
        with open(self.path, "wb") as handle:
            handle.write(text.encode("utf-8"))

    def test_stdin_to_stdout(self):
        result = run("--strip", stdin=TEXT.encode("utf-8"))
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout.decode("utf-8"), STRIPPED_TEXT)

    def test_without_the_option_nothing_more_is_stripped(self):
        result = run(stdin=TEXT.encode("utf-8"))
        self.assertEqual(result.stdout.decode("utf-8"), format_text(TEXT))
        self.assertIn(NBSP + "Fig" + NBSP, result.stdout.decode("utf-8"))

    def test_help_names_the_option(self):
        self.assertIn(b"--strip", run("--help").stdout)

    def test_check_reports_white_space_at_cell_ends(self):
        self.save(format_text(TEXT))
        self.assertEqual(run("--check", self.path).returncode, 0)
        result = run("--check", "--strip", self.path)
        self.assertEqual(result.returncode, 1)
        self.assertIn(b"is not formatted", result.stderr)

    def test_check_passes_on_stripped_file(self):
        self.save(STRIPPED_TEXT)
        result = run("--check", "--strip", self.path)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stderr, b"")

    def test_check_diff_shows_the_stripped_rows(self):
        self.save(format_text(TEXT))
        result = run("--check", "--diff", "--strip", self.path)
        self.assertEqual(result.returncode, 1)
        self.assertIn("+| Fig        | 12000 |", result.stdout.decode("utf-8"))

    def test_write_rewrites_the_file(self):
        self.save(TEXT)
        result = run("--write", "--strip", self.path)
        self.assertEqual(result.returncode, 0)
        with open(self.path, "rb") as handle:
            self.assertEqual(handle.read().decode("utf-8"), STRIPPED_TEXT)
        self.assertEqual(run("--write", "--strip", self.path).stdout, b"")

    def test_with_max_width(self):
        text = f"|a|\n|-|\n|{NBSP}{NBSP}abcde{NBSP}|\n"
        result = run("--strip", "--max-width", "5", stdin=text.encode("utf-8"))
        self.assertEqual(
            result.stdout.decode("utf-8"), "| a     |\n| ----- |\n| abcde |\n"
        )
        self.save(text)
        self.assertEqual(
            run("--check", "--strip", "--max-width", "5", self.path).returncode, 1
        )

    def test_with_align(self):
        result = run("--strip", "--align", "right", stdin=TEXT.encode("utf-8"))
        self.assertIn("|        Fig | 12000 |", result.stdout.decode("utf-8"))

    def test_with_tabs(self):
        result = run("--strip", "--tabs", stdin=f"a\tb\n{NBSP}x\t1\n".encode("utf-8"))
        self.assertEqual(
            result.stdout.decode("utf-8"),
            "| a   | b   |\n| --- | --- |\n| x   | 1   |\n",
        )


if __name__ == "__main__":
    unittest.main()
