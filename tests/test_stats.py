import os
import tempfile
import unittest

from mdtable.cli import format_text

from .test_cli import MESSY, TIDY, run
from .test_readme import read_readme

NO_TABLES = b"# Title\n\njust text\n"
# One table too long for its header: the file is refused.
BROKEN = b"|a|\n|-|\n|1|2|\n"


def line(found, changed):
    noun = "table" if found == 1 else "tables"
    return f"mdtable: {found} {noun} found, {changed} changed\n".encode()


class FormatTextStatsTest(unittest.TestCase):
    def test_counts_are_added_to_the_list(self):
        stats = [0, 0]
        format_text((MESSY + TIDY).decode(), stats=stats)
        self.assertEqual(stats, [2, 1])
        format_text(MESSY.decode(), stats=stats)
        self.assertEqual(stats, [3, 2])

    def test_result_is_the_same_with_and_without_stats(self):
        text = (MESSY + TIDY).decode()
        self.assertEqual(format_text(text, stats=[0, 0]), format_text(text))

    def test_indented_formatted_table_is_not_changed(self):
        stats = [0, 0]
        text = "- item\n\n  | a   |\n  | --- |\n  | 1   |\n"
        self.assertEqual(format_text(text, stats=stats), text)
        self.assertEqual(stats, [1, 0])

    def test_table_in_code_fence_is_not_found(self):
        stats = [0, 0]
        format_text("```\n|a|\n|-|\n```\n", stats=stats)
        self.assertEqual(stats, [0, 0])

    def test_options_decide_what_is_changed(self):
        stats = [0, 0]
        format_text(TIDY.decode(), compact=True, stats=stats)
        self.assertEqual(stats, [1, 1])

    def test_failure_leaves_stats_alone(self):
        stats = [0, 0]
        with self.assertRaises(ValueError):
            format_text((MESSY + b"\n" + BROKEN).decode(), stats=stats)
        self.assertEqual(stats, [0, 0])


class CommandLineStatsTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = directory.name

    def write(self, name, data):
        path = os.path.join(self.directory, name)
        with open(path, "wb") as handle:
            handle.write(data)
        return path

    def test_no_tables(self):
        result = run("--stats", stdin=NO_TABLES)
        self.assertEqual(
            (result.returncode, result.stdout, result.stderr),
            (0, NO_TABLES, line(0, 0)),
        )

    def test_formatted_table_is_found_but_not_changed(self):
        result = run("--stats", stdin=TIDY)
        self.assertEqual(
            (result.returncode, result.stdout, result.stderr),
            (0, TIDY, line(1, 0)),
        )

    def test_unformatted_table_is_changed(self):
        result = run("--stats", stdin=MESSY)
        self.assertEqual(
            (result.returncode, result.stdout, result.stderr),
            (0, TIDY, line(1, 1)),
        )

    def test_several_tables_in_one_input(self):
        result = run("--stats", stdin=MESSY + TIDY + MESSY)
        self.assertEqual(result.stderr, line(3, 2))

    def test_without_stats_stderr_is_empty(self):
        self.assertEqual(run(stdin=MESSY).stderr, b"")

    def test_stdout_and_exit_code_match_run_without_stats(self):
        for args, data in (
            ([], MESSY),
            ([], TIDY),
            (["--check"], MESSY),
            (["--check"], TIDY),
            (["--check", "--diff"], MESSY),
            (["--compact"], TIDY),
            ([], BROKEN),
            ([], b"\xff"),
        ):
            with self.subTest(args=args, data=data):
                plain = run(*args, stdin=data)
                counted = run(*args, "--stats", stdin=data)
                self.assertEqual(counted.stdout, plain.stdout)
                self.assertEqual(counted.returncode, plain.returncode)
                self.assertTrue(counted.stderr.startswith(plain.stderr))
                self.assertIn(b"found, ", counted.stderr[len(plain.stderr):])

    def test_check_counts_across_files(self):
        result = run(
            "--check",
            "--stats",
            self.write("a.md", MESSY + MESSY),
            self.write("b.md", TIDY),
            self.write("c.md", NO_TABLES),
        )
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, b"")
        self.assertEqual(result.stderr.splitlines(True)[-1], line(3, 2))
        self.assertEqual(result.stderr.count(b"found"), 1)

    def test_write_counts_across_files_and_rewrites(self):
        messy = self.write("a.md", MESSY)
        tidy = self.write("b.md", TIDY + MESSY)
        result = run("--write", "--stats", messy, tidy)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(
            result.stdout, os.fsencode(messy) + b"\n" + os.fsencode(tidy) + b"\n"
        )
        self.assertEqual(result.stderr, line(3, 2))
        with open(messy, "rb") as handle:
            self.assertEqual(handle.read(), TIDY)

    def test_failed_file_adds_nothing_and_line_comes_last(self):
        result = run(
            "--check",
            "--stats",
            self.write("bad.md", MESSY + b"\n" + BROKEN),
            os.path.join(self.directory, "absent.md"),
            self.write("ok.md", MESSY),
        )
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stderr.splitlines(True)[-1], line(1, 1))

    def test_other_options_decide_what_is_changed(self):
        self.assertEqual(run("--stats", "--compact", stdin=TIDY).stderr, line(1, 1))

    def test_tabs_with_stats_is_wrong_usage(self):
        result = run("--tabs", "--stats", stdin=b"a\tb\n")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, b"")
        self.assertIn(b"--tabs cannot be combined with --stats", result.stderr)

    def test_help_and_readme_mention_stats(self):
        self.assertIn(b"--stats", run("--help").stdout)
        self.assertIn("--stats", read_readme())


if __name__ == "__main__":
    unittest.main()
