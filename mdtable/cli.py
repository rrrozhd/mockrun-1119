"""Command line: read Markdown, line up its pipe tables, write it back."""

import argparse
import difflib
import os
import shutil
import sys
import tempfile

from . import __version__
from .format import (
    HEADER_CASES,
    NoSuchColumnError,
    RowTooLongError,
    check_columns,
    check_compact,
    check_header_case,
    check_max_rows,
    check_max_width,
    check_min_width,
    check_reverse,
    check_skip_rows,
    check_sort,
    check_sort_desc,
    check_truncate,
    format_table,
    is_empty_row,
    parse_align,
    parse_columns,
)
from .tables import find_tables
from .tsv import tsv_to_table


def _align(value):
    try:
        return parse_align(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError(str(error))


def _columns(value):
    try:
        return parse_columns(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError(str(error))


def format_text(
    text,
    align=None,
    *,
    max_width=None,
    min_width=None,
    sort=None,
    reverse=False,
    header_case=None,
    compact=False,
    outer_pipes=True,
    strip=False,
    drop_empty_rows=False,
    columns=None,
    number_rows=False,
    transpose=False,
    truncate=None,
    sort_desc=None,
    strip_code=False,
    max_rows=None,
    strip_bold=False,
    skip_rows=None,
    stats=None,
):
    """Return text with every pipe table formatted and all else untouched.

    align, if given, is a list of "left", "right" or "center" that sets the
    alignment of every table's columns, from the first one on.

    max_width, min_width, sort, reverse, header_case, compact, outer_pipes,
    strip, drop_empty_rows, columns, number_rows, transpose, truncate,
    sort_desc, strip_code, max_rows, strip_bold and skip_rows, if given, are
    passed on to format_table for every table. A body row that
    drop_empty_rows, skip_rows or max_rows leaves out goes with its line
    ending, so the lines around the table stay where they were. A transposed table can have more or fewer lines than it
    had: its lines end as its header line did, but for the last, which ends
    as the table's last line did.

    stats, if given, is a list of two numbers: the number of tables found in
    text is added to the first and the number of those whose lines formatting
    changed to the second. It is left as it was when ValueError is raised.

    A table row with more cells than its header raises ValueError, whose
    message gives the row's line number in text. So does a table with fewer
    columns than columns asks for, with the line number of its header.
    """
    check_max_width(max_width)
    check_min_width(min_width, max_width)
    check_sort(sort)
    check_reverse(reverse, sort)
    check_sort_desc(sort_desc, sort, reverse)
    check_header_case(header_case)
    check_compact(compact, min_width)
    check_columns(columns)
    check_truncate(truncate)
    check_max_rows(max_rows)
    check_skip_rows(skip_rows)
    parts = text.split("\n")
    # Each line keeps its own ending ("\n", "\r\n" or none) so it can be put back.
    bodies = [part[:-1] if part.endswith("\r") else part for part in parts]
    endings = [part[len(body):] + "\n" for part, body in zip(parts, bodies)]
    endings[-1] = endings[-1][:-1]  # nothing follows the last newline
    found = changed = 0
    removed = 0  # lines dropped from the tables before this one
    for first, last in find_tables(bodies):
        start, end = first - removed, last - removed
        # format_table drops leading spaces; put the header's back so a table
        # nested under a list item stays in it.
        header = bodies[start]
        indent = header[: len(header) - len(header.lstrip(" "))]
        try:
            rows = format_table(
                bodies[start:end],
                align,
                max_width=max_width,
                min_width=min_width,
                sort=sort,
                reverse=reverse,
                header_case=header_case,
                compact=compact,
                outer_pipes=outer_pipes,
                strip=strip,
                drop_empty_rows=drop_empty_rows,
                columns=columns,
                number_rows=number_rows,
                transpose=transpose,
                truncate=truncate,
                sort_desc=sort_desc,
                strip_code=strip_code,
                max_rows=max_rows,
                strip_bold=strip_bold,
                skip_rows=skip_rows,
            )
        except RowTooLongError as error:
            raise ValueError(
                f"line {first + error.row + 1}: table row {error.detail}"
            ) from None
        except NoSuchColumnError as error:
            raise ValueError(f"line {first + 1}: table {error.detail}") from None
        rows = [indent + row for row in rows]
        found += 1
        changed += rows != bodies[start:end]
        if transpose:
            # The lines are not the ones the table had: each ends as the
            # header did, and the last as the table's last line did, so a
            # file's last line keeps its ending.
            endings[start:end] = [endings[start]] * (len(rows) - 1) + [
                endings[end - 1]
            ]
            removed += end - start - len(rows)
        elif len(rows) < end - start:
            # Rows were dropped: their endings go too, but the table's last
            # line ends as it did, so a file's last line keeps its ending.
            kept = [
                endings[index]
                for index in range(start, end)
                if index < start + 2
                or not drop_empty_rows
                or not is_empty_row(
                    bodies[index], strip_code=strip_code, strip_bold=strip_bold
                )
            ]
            if skip_rows:
                del kept[2:2 + skip_rows]  # skip_rows left out the first ones
            del kept[len(rows):]  # max_rows left out the rows after these
            kept[-1] = endings[end - 1]
            endings[start:end] = kept
            removed += end - start - len(rows)
        bodies[start:end] = rows
    if stats is not None:
        stats[0] += found
        stats[1] += changed
    return "".join(body + ending for body, ending in zip(bodies, endings))


LINE_ENDINGS = {"lf": "\n", "crlf": "\r\n"}


def set_line_endings(text, end_of_line):
    """Return text with every line ending written as end_of_line asks.

    end_of_line is "lf" or "crlf". A "\r" that is not part of a line ending
    is kept, and a last line with no ending stays without one.
    """
    ending = LINE_ENDINGS[end_of_line]
    return text.replace("\r\n", "\n").replace("\n", ending)


def _replace(path, data):
    """Give path new contents without ever leaving half a file behind."""
    target = os.path.realpath(path)  # rewrite a symlink's target, keep the link
    if os.stat(target).st_nlink > 1:
        # A rename would leave the file's other names on the old contents.
        raise OSError(0, "has other hard links, not rewritten")
    descriptor, temporary = tempfile.mkstemp(
        dir=os.path.dirname(target), prefix=".mdtable-"
    )
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(data)
        shutil.copymode(target, temporary)
        os.replace(temporary, target)
    except BaseException:
        os.unlink(temporary)
        raise


def _lines(text):
    """Split text after each "\n" only, so a "\r" stays with its line."""
    lines = text.split("\n")
    last = lines.pop()
    lines = [line + "\n" for line in lines]
    if last:
        lines.append(last)
    return lines


def unified_diff(text, result, name):
    """Return a unified diff that turns text into result, both called name.

    A last line with no newline is followed by the usual marker line, so the
    diff stays one line per line.
    """
    output = []
    for line in difflib.unified_diff(
        _lines(text), _lines(result), fromfile=name, tofile=name
    ):
        output.append(line)
        if not line.endswith("\n"):
            output.append("\n\\ No newline at end of file\n")
    return "".join(output)


def _positive(value):
    try:
        number = int(value)
    except ValueError:
        number = 0
    if number < 1:
        raise argparse.ArgumentTypeError(
            f"must be a positive whole number, not {value!r}"
        )
    return number


def _non_negative(value):
    try:
        number = int(value)
    except ValueError:
        number = -1
    if number < 0:
        raise argparse.ArgumentTypeError(
            f"must be a whole number that is 0 or more, not {value!r}"
        )
    return number


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="mdtable",
        description="Line up the columns of Markdown pipe tables.",
    )
    parser.add_argument(
        "files", nargs="*", metavar="FILE", help="Markdown file (default: stdin)"
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--check",
        action="store_true",
        help="write nothing; exit 1 if any input is not formatted",
    )
    mode.add_argument(
        "--write",
        action="store_true",
        help="rewrite each FILE in place and print the ones that changed",
    )
    parser.add_argument(
        "--diff",
        action="store_true",
        help="with --check, print a unified diff of what formatting would "
        "change in each input that is not formatted",
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="with --check, print nothing about inputs that are not "
        "formatted; the exit code alone tells the result",
    )
    parser.add_argument(
        "--max-width",
        type=_positive,
        metavar="N",
        help="cut cells wider than N columns, ending them with an ellipsis",
    )
    parser.add_argument(
        "--min-width",
        type=_positive,
        metavar="N",
        help="make every column at least N columns wide",
    )
    parser.add_argument(
        "--compact",
        action="store_true",
        help="write tables without padding: one space around each cell, "
        "and ---, :--, --: or :-: in the alignment row",
    )
    parser.add_argument(
        "--no-outer-pipes",
        action="store_true",
        help="write each row without its leading and trailing pipe, unless "
        "the table needs them to stay the same table",
    )
    parser.add_argument(
        "--strip",
        action="store_true",
        help="remove every kind of white space from both ends of each cell, "
        "such as no-break spaces, before the columns are lined up",
    )
    parser.add_argument(
        "--strip-code",
        action="store_true",
        help="remove the backticks around inline code in every table's "
        "cells, keeping the code's text",
    )
    parser.add_argument(
        "--strip-bold",
        action="store_true",
        help="remove the ** around bold text in every table's cells, "
        "keeping the text",
    )
    parser.add_argument(
        "--drop-empty-rows",
        action="store_true",
        help="leave out every body row whose cells are all empty; the "
        "header and the alignment row are always kept",
    )
    parser.add_argument(
        "--sort",
        type=_positive,
        metavar="N",
        help="sort every table's body rows by column N, counted from 1: as "
        "numbers when every cell in the column is one, else as text",
    )
    parser.add_argument(
        "--reverse",
        action="store_true",
        help="with --sort, put the largest first instead of the smallest",
    )
    parser.add_argument(
        "--sort-desc",
        type=_positive,
        metavar="N",
        help="sort every table's body rows by column N, counted from 1, "
        "largest first: as numbers when every cell in the column is one, "
        "else as text",
    )
    parser.add_argument(
        "--header-case",
        choices=HEADER_CASES,
        help="rewrite every table's header cells in upper, lower or title "
        "case; the other rows keep theirs",
    )
    parser.add_argument(
        "--upper-header",
        action="store_true",
        help="rewrite every table's header cells in upper case: the same as "
        "--header-case upper, and it wins over another --header-case",
    )
    parser.add_argument(
        "--lower-header",
        action="store_true",
        help="rewrite every table's header cells in lower case: the same as "
        "--header-case lower, and it wins over another --header-case",
    )
    parser.add_argument(
        "--align",
        type=_align,
        metavar="LIST",
        help="set column alignment in every table: left, right or center, "
        "one per column, separated by commas (e.g. left,right,center)",
    )
    parser.add_argument(
        "--columns",
        type=_columns,
        metavar="LIST",
        help="keep only these columns of every table, in the order given: "
        "column numbers counted from 1, separated by commas (e.g. 1,3)",
    )
    parser.add_argument(
        "--number-rows",
        action="store_true",
        help="give every table a new first column, headed #, that numbers "
        "its body rows from 1",
    )
    parser.add_argument(
        "--transpose",
        action="store_true",
        help="swap the rows and columns of every table: the header row "
        "becomes the first column and the first column the header row",
    )
    parser.add_argument(
        "--truncate",
        type=_positive,
        metavar="N",
        help="cut cells longer than N characters to their first N-1 "
        "characters plus an ellipsis",
    )
    parser.add_argument(
        "--max-rows",
        type=_non_negative,
        metavar="N",
        help="write every table with only its first N body rows; the header "
        "and the alignment row are always kept",
    )
    parser.add_argument(
        "--skip-rows",
        type=_non_negative,
        metavar="N",
        help="write every table without its first N body rows; the header "
        "and the alignment row are always kept",
    )
    parser.add_argument(
        "--tabs",
        action="store_true",
        help="read tab-separated lines instead of Markdown and print them "
        "as one table, the first line as its header",
    )
    parser.add_argument(
        "--stats",
        action="store_true",
        help="when done, print to stderr how many tables were found and how "
        "many of them formatting changed",
    )
    parser.add_argument(
        "--end-of-line",
        choices=sorted(LINE_ENDINGS),
        help="write every line of the output with this line ending, "
        "whatever the input had (default: each line keeps its own)",
    )
    parser.add_argument("--version", action="version", version=__version__)
    args = parser.parse_args(argv)
    if args.upper_header and args.lower_header:
        parser.error("--upper-header cannot be combined with --lower-header")
    if args.upper_header:
        args.header_case = "upper"
    if args.lower_header:
        args.header_case = "lower"
    if args.tabs and (args.check or args.write):
        parser.error("--tabs cannot be combined with --check or --write")
    if args.tabs and args.stats:
        parser.error("--tabs cannot be combined with --stats")
    if args.write and not args.files:
        parser.error("--write needs at least one FILE")
    if args.diff and not args.check:
        parser.error("--diff needs --check")
    if args.quiet and not args.check:
        parser.error("--quiet needs --check")
    if args.quiet and args.diff:
        parser.error("--quiet cannot be combined with --diff")
    if args.quiet and args.stats:
        parser.error("--quiet cannot be combined with --stats")
    if args.sort_desc is not None and args.sort is not None:
        parser.error("--sort-desc cannot be combined with --sort")
    if args.sort_desc is not None and args.reverse:
        parser.error("--sort-desc cannot be combined with --reverse")
    if args.reverse and args.sort is None:
        parser.error("--reverse needs --sort")
    if (
        args.min_width is not None
        and args.max_width is not None
        and args.min_width > args.max_width
    ):
        parser.error(
            f"--min-width {args.min_width} is greater than "
            f"--max-width {args.max_width}"
        )
    if args.compact and args.min_width is not None:
        parser.error("--compact cannot be combined with --min-width")
    if len(args.files) > 1 and not (args.check or args.write):
        parser.error("several files need --check or --write")

    status = 0
    stats = [0, 0] if args.stats else None
    for path in args.files or [None]:
        name = path or "stdin"
        try:
            if path is None:
                data = sys.stdin.buffer.read()
            else:
                with open(path, "rb") as handle:
                    data = handle.read()
            # Bytes in and out: text mode would rewrite line endings.
            text = data.decode("utf-8")
            options = {} if args.tabs else {"stats": stats}
            convert = tsv_to_table if args.tabs else format_text
            result = convert(
                text,
                args.align,
                **options,
                max_width=args.max_width,
                min_width=args.min_width,
                sort=args.sort,
                reverse=args.reverse,
                header_case=args.header_case,
                compact=args.compact,
                outer_pipes=not args.no_outer_pipes,
                strip=args.strip,
                drop_empty_rows=args.drop_empty_rows,
                columns=args.columns,
                number_rows=args.number_rows,
                transpose=args.transpose,
                truncate=args.truncate,
                sort_desc=args.sort_desc,
                strip_code=args.strip_code,
                max_rows=args.max_rows,
                strip_bold=args.strip_bold,
                skip_rows=args.skip_rows,
            )
            if args.end_of_line is not None:
                result = set_line_endings(result, args.end_of_line)
            if args.check:
                if result != text:
                    if not args.quiet:
                        print(
                            f"mdtable: {name} is not formatted", file=sys.stderr
                        )
                    if args.diff:
                        # Bytes, as for --write: line endings and any file
                        # name are printed as they are.
                        sys.stdout.buffer.write(
                            unified_diff(text, result, name).encode(
                                "utf-8", "surrogateescape"
                            )
                        )
                    status = max(status, 1)
            elif args.write:
                if result != text:
                    _replace(path, result.encode("utf-8"))
                    # Bytes, so a name the terminal's encoding lacks still prints.
                    sys.stdout.buffer.write(os.fsencode(path) + b"\n")
            else:
                sys.stdout.buffer.write(result.encode("utf-8"))
        except UnicodeDecodeError:
            print(f"mdtable: {name}: not valid UTF-8", file=sys.stderr)
            status = 2
        except ValueError as error:
            # A row longer than its table's header, or a table without a
            # column that --columns asks for: nothing is written.
            print(f"mdtable: {name}: {error}", file=sys.stderr)
            status = 2
        except OSError as error:
            print(f"mdtable: {name}: {error.strerror}", file=sys.stderr)
            status = 2
    if stats is not None:
        found, changed = stats
        noun = "table" if found == 1 else "tables"
        print(f"mdtable: {found} {noun} found, {changed} changed", file=sys.stderr)
    return status
