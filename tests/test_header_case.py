import os
import tempfile
import unittest

from mdtable.cli import format_text
from mdtable.format import change_case, format_table

from .test_cli import run

TABLE = ["|item NAME|unit-price|", "|---|--:|", "|fig Tree|0.40|", "|APPLE|1.20|"]
TEXT = "\n".join(TABLE) + "\n"


class ChangeCaseTest(unittest.TestCase):
    def test_upper_and_lower(self):
        self.assertEqual(change_case("item NAME", "upper"), "ITEM NAME")
        self.assertEqual(change_case("item NAME", "lower"), "item name")

    def test_title_capitalises_each_word(self):
        self.assertEqual(change_case("item NAME", "title"), "Item Name")
        self.assertEqual(change_case("unit-price", "title"), "Unit-Price")
        self.assertEqual(change_case("user_id", "title"), "User_Id")
        self.assertEqual(change_case("2nd try", "title"), "2nd Try")

    def test_title_keeps_an_apostrophe_inside_a_word(self):
        self.assertEqual(change_case("don't STOP", "title"), "Don't Stop")
        self.assertEqual(
            change_case("l’été", "title"), "L’été"
        )
        self.assertEqual(change_case("'quoted'", "title"), "'Quoted'")

    def test_other_scripts(self):
        self.assertEqual(
            change_case("été мир", "upper"),
            "ÉTÉ МИР",
        )
        self.assertEqual(
            change_case("ÉTÉ МИР", "title"),
            "Été Мир",
        )
        self.assertEqual(change_case("東京", "title"), "東京")

    def test_empty_cell(self):
        for case in ("upper", "lower", "title"):
            self.assertEqual(change_case("", case), "")

    def test_unknown_case_is_refused(self):
        with self.assertRaises(ValueError):
            change_case("a", "camel")


class FormatTableHeaderCaseTest(unittest.TestCase):
    def test_each_case_rewrites_the_header_only(self):
        plain = format_table(list(TABLE))
        headers = {
            "upper": "| ITEM NAME | UNIT-PRICE |",
            "lower": "| item name | unit-price |",
            "title": "| Item Name | Unit-Price |",
        }
        for case, header in headers.items():
            with self.subTest(case=case):
                rows = format_table(list(TABLE), header_case=case)
                self.assertEqual(rows[0], header)
                self.assertEqual(rows[1:], plain[1:])

    def test_none_changes_nothing(self):
        self.assertEqual(
            format_table(list(TABLE), header_case=None), format_table(list(TABLE))
        )

    def test_columns_follow_a_header_that_grows(self):
        self.assertEqual(
            format_table(["|straße|n|", "|-|-|", "|a|1|"], header_case="upper"),
            ["| STRASSE | N   |", "| ------- | --- |", "| a       | 1   |"],
        )

    def test_unknown_case_is_refused(self):
        for case in ("camel", "UPPER", "", True):
            with self.subTest(case=case):
                with self.assertRaises(ValueError):
                    format_table(list(TABLE), header_case=case)

    def test_header_only_table(self):
        self.assertEqual(
            format_table(["|ab|", "|-|"], header_case="upper"),
            ["| AB  |", "| --- |"],
        )

    def test_case_is_changed_before_the_cut(self):
        rows = format_table(
            ["|straße|", "|-|", "|a|"], header_case="upper", max_width=6
        )
        self.assertEqual(rows[0], "| STRAS… |")

    def test_with_sort_align_and_min_width(self):
        self.assertEqual(
            format_table(
                list(TABLE), ["right"], header_case="upper", sort=2, min_width=12
            ),
            [
                "|    ITEM NAME |   UNIT-PRICE |",
                "| -----------: | -----------: |",
                "|     fig Tree |         0.40 |",
                "|        APPLE |         1.20 |",
            ],
        )

    def test_sort_does_not_move_the_header(self):
        rows = format_table(["|zz|", "|-|", "|b|", "|a|"], header_case="upper", sort=1)
        self.assertEqual(rows, ["| ZZ  |", "| --- |", "| a   |", "| b   |"])


class FormatTextHeaderCaseTest(unittest.TestCase):
    def test_every_table_and_nothing_else(self):
        text = (
            "# title here\n\n|ab|\n|-|\n|cd|\n\ntext\n\n"
            "  |ef|\n  |-|\n\n```\n|gh|\n|-|\n```\n"
        )
        self.assertEqual(
            format_text(text, header_case="upper"),
            "# title here\n\n| AB  |\n| --- |\n| cd  |\n\ntext\n\n"
            "  | EF  |\n  | --- |\n\n```\n|gh|\n|-|\n```\n",
        )

    def test_crlf_is_kept(self):
        self.assertEqual(
            format_text("|ab|\r\n|-|\r\n|cd|\r\n", header_case="upper"),
            "| AB  |\r\n| --- |\r\n| cd  |\r\n",
        )

    def test_result_is_stable(self):
        for case in ("upper", "lower", "title"):
            once = format_text(TEXT, header_case=case)
            self.assertEqual(format_text(once, header_case=case), once)

    def test_unknown_case_is_refused(self):
        with self.assertRaises(ValueError):
            format_text("no table\n", header_case="camel")


class CommandLineHeaderCaseTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = directory.name

    def path(self, name, text):
        path = os.path.join(self.directory, name)
        with open(path, "wb") as handle:
            handle.write(text.encode("utf-8"))
        return path

    def test_stdin_to_stdout(self):
        for case in ("upper", "lower", "title"):
            with self.subTest(case=case):
                result = run("--header-case", case, stdin=TEXT.encode())
                self.assertEqual(result.returncode, 0)
                self.assertEqual(
                    result.stdout.decode(), format_text(TEXT, header_case=case)
                )

    def test_without_the_option_the_header_keeps_its_case(self):
        result = run(stdin=TEXT.encode())
        self.assertEqual(
            result.stdout.decode().splitlines()[0], "| item NAME | unit-price |"
        )

    def test_invalid_value_is_wrong_usage(self):
        for value in ("camel", "UPPER", ""):
            with self.subTest(value=value):
                result = run("--header-case", value, stdin=TEXT.encode())
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, b"")
                self.assertIn(b"--header-case", result.stderr)

    def test_missing_value_is_wrong_usage(self):
        self.assertEqual(run("--header-case", stdin=b"").returncode, 2)

    def test_check(self):
        tidy = self.path("tidy.md", format_text(TEXT))
        self.assertEqual(run("--check", tidy).returncode, 0)
        self.assertEqual(run("--check", "--header-case", "upper", tidy).returncode, 1)
        upper = self.path("upper.md", format_text(TEXT, header_case="upper"))
        self.assertEqual(run("--check", "--header-case", "upper", upper).returncode, 0)

    def test_check_diff_shows_only_the_header(self):
        tidy = self.path("tidy.md", format_text(TEXT))
        result = run("--check", "--diff", "--header-case", "upper", tidy)
        self.assertEqual(result.returncode, 1)
        changed = [
            line
            for line in result.stdout.decode().splitlines()
            if line[:1] in ("+", "-") and line[:3] not in ("+++", "---")
        ]
        self.assertEqual(
            changed, ["-| item NAME | unit-price |", "+| ITEM NAME | UNIT-PRICE |"]
        )

    def test_write(self):
        path = self.path("notes.md", TEXT)
        result = run("--write", "--header-case", "title", path)
        self.assertEqual(result.returncode, 0)
        with open(path, encoding="utf-8", newline="") as handle:
            self.assertEqual(handle.read(), format_text(TEXT, header_case="title"))

    def test_with_sort_and_min_width(self):
        result = run(
            "--header-case", "upper", "--sort", "1", "--min-width", "12",
            stdin=TEXT.encode(),
        )
        self.assertEqual(result.returncode, 0)
        self.assertEqual(
            result.stdout.decode(),
            "| ITEM NAME    |   UNIT-PRICE |\n"
            "| ------------ | -----------: |\n"
            "| APPLE        |         1.20 |\n"
            "| fig Tree     |         0.40 |\n",
        )


if __name__ == "__main__":
    unittest.main()
