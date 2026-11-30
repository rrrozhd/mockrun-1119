import unittest

from mdtable.format import RowTooLongError, display_width, format_table, parse_align


class FormatTableTests(unittest.TestCase):
    def check_table(self, source, expected):
        result = format_table(source)
        self.assertEqual(result, expected)
        self.assertEqual(len(result), len(source))
        self.assertEqual(format_table(result), result)

    def test_alignments_and_longest_cell_determine_padding(self):
        self.check_table(
            ["L|R|C|N", ":---|---:|:---:|---", "longer|123456|ab|界"],
            ["| L      |      R |   C   | N   |",
             "| :----- | -----: | :---: | --- |",
             "| longer | 123456 |  ab   | 界  |"],
        )

    def test_align_sets_markers_and_padding(self):
        source = ["L|R|C", "---|---|---", "longer|123456|ab"]
        expected = ["| L      |      R |   C   |",
                    "| :----- | -----: | :---: |",
                    "| longer | 123456 |  ab   |"]
        result = format_table(source, align=["left", "right", "center"])
        self.assertEqual(result, expected)
        self.assertEqual(format_table(result), expected)

    def test_align_replaces_existing_alignment(self):
        self.assertEqual(
            format_table(["a|b", "--:|:-:", "xxxxx|yyyyy"], align=["center", "left"]),
            ["|   a   | b     |", "| :---: | :---- |", "| xxxxx | yyyyy |"],
        )

    def test_align_shorter_than_table_keeps_the_other_columns(self):
        self.assertEqual(
            format_table(["a|b|c", "-|:-:|-", "xxxx|yyyyy|zzzz"], align=["right"]),
            ["|    a |   b   | c    |", "| ---: | :---: | ---- |",
             "| xxxx | yyyyy | zzzz |"],
        )

    def test_align_longer_than_table_ignores_the_extra_entries(self):
        self.assertEqual(
            format_table(["a", "-", "xxxx"], align=["right", "center", "left"]),
            ["|    a |", "| ---: |", "| xxxx |"],
        )

    def test_no_align_keeps_the_table_alignment(self):
        source = ["a|b", ":-|-:", "xxxx|yyyy"]
        self.assertEqual(format_table(source, align=None), format_table(source))
        self.assertEqual(format_table(source, align=[]), format_table(source))

    def test_invalid_align_raises(self):
        for align in (["middle"], ["left", ""], ["right", "justify", "left"]):
            with self.subTest(align=align):
                with self.assertRaisesRegex(ValueError, "invalid alignment"):
                    format_table(["a", "-", "x"], align=align)

    def test_parse_align(self):
        self.assertEqual(parse_align("left,right,center"), ["left", "right", "center"])
        self.assertEqual(parse_align(" Left , CENTRE "), ["left", "centre"])
        for value in ("", "left,,right", "left,middle", "l"):
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValueError, "use left, right or center"):
                    parse_align(value)

    def test_wide_characters_count_two_columns(self):
        self.check_table(
            ["Name|Left|Mid|Right", ":-|:-|:-:|-:",
             "東京都|x|日本|😀", "a|漢字漢字|b|c"],
            ["| Name   | Left     |  Mid  | Right |",
             "| :----- | :------- | :---: | ----: |",
             "| 東京都 | x        | 日本  |    😀 |",
             "| a      | 漢字漢字 |   b   |     c |"],
        )

    def test_fullwidth_forms_count_two_columns(self):
        self.check_table(
            ["a|b", "-|-", "ＡＢ|x"],
            ["| a    | b   |", "| ---- | --- |", "| ＡＢ | x   |"],
        )

    def test_combining_and_format_characters_count_zero_columns(self):
        decomposed = "été"  # "été" with combining acute accents
        emoji = "❤️"  # heart with a variation selector
        self.check_table(
            ["word|x", "-|-", decomposed + "|" + emoji],
            ["| word | x   |", "| ---- | --- |",
             "| " + decomposed + "  | " + emoji + "   |"],
        )

    def test_display_width(self):
        cases = {
            "": 0, "abc": 3, "界": 2, "日本語": 6, "😀": 2, "ＡＢ": 4,
            "é": 1, "​": 0, "a‍b": 2, "ｱ": 1,
        }
        for text, width in cases.items():
            with self.subTest(text=text):
                self.assertEqual(display_width(text), width)

    def test_narrow_centered_column_fits_the_marker(self):
        self.check_table(["|x|", "|:-:|"], ["|   x   |", "| :---: |"])

    def test_short_rows_gain_empty_cells(self):
        self.check_table(
            ["a|b|c", "---|---:|---", "|s|", "||z|", "|1|2|3|"],
            ["| a   |    b | c   |", "| --- | ---: | --- |",
             "| s   |      |     |", "|     |    z |     |",
             "| 1   |    2 | 3   |"],
        )

    def test_row_longer_than_header_is_refused_and_named(self):
        lines = ["a|b", "---|---", "|1|2|", "|1|2|third|"]
        with self.assertRaises(RowTooLongError) as caught:
            format_table(lines)
        self.assertIsInstance(caught.exception, ValueError)
        self.assertEqual(caught.exception.row, 3)
        self.assertEqual(
            str(caught.exception),
            "line 4 of the table has 3 cells, but the header has only 2",
        )

    def test_row_with_an_empty_extra_cell_is_refused(self):
        with self.assertRaises(RowTooLongError):
            format_table(["a|b", "---|---", "|1|2||"])

    def test_escaped_pipes_and_outer_pipes(self):
        self.check_table(
            ["a|b", "-|-", r"one\|two|tail\|", r"a\\|b", "|end||"],
            ["| a        | b      |", "| -------- | ------ |",
             r"| one\|two | tail\| |", r"| a\\      | b      |",
             "| end      |        |"],
        )
