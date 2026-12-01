"""Format the lines of one Markdown pipe table."""

import re
import unicodedata
from decimal import Decimal

ELLIPSIS = "\u2026"


def display_width(text: str) -> int:
    """Return how many columns text takes in a monospace terminal.

    East Asian wide and fullwidth characters take two columns; combining
    marks, enclosing marks and format characters (such as zero-width joiners
    and variation selectors) take none; everything else takes one.
    """
    width = 0
    for char in text:
        if unicodedata.category(char) in ("Mn", "Me", "Cf"):
            continue
        width += 2 if unicodedata.east_asian_width(char) in ("W", "F") else 1
    return width


def _split_row(line: str) -> list[str]:
    line = line.strip(" \t")
    cells = []
    start = 0
    # Consume backslash escapes as pairs so only unescaped pipes split cells.
    for token in re.finditer(r"\\.|[|]", line):
        if token[0] == "|":
            if token.start() > 0:
                cells.append(line[start:token.start()].strip(" \t"))
            start = token.end()
    if start < len(line):
        cells.append(line[start:].strip(" \t"))
    return cells


def _pad(cell: str, width: int, marker: str) -> str:
    space = width - display_width(cell)
    if marker.endswith(":"):
        if marker.startswith(":"):
            left = space // 2
            return " " * left + cell + " " * (space - left)
        return " " * space + cell
    return cell + " " * space


def check_max_width(max_width):
    """Raise ValueError unless max_width is None or a positive integer."""
    if max_width is None:
        return
    if isinstance(max_width, bool) or not isinstance(max_width, int):
        raise ValueError(f"max width must be a positive integer, not {max_width!r}")
    if max_width < 1:
        raise ValueError(f"max width must be a positive integer, not {max_width}")


def check_min_width(min_width, max_width=None):
    """Raise ValueError unless min_width is None or a positive integer.

    It must not be greater than max_width either, when both are given.
    """
    if min_width is None:
        return
    if isinstance(min_width, bool) or not isinstance(min_width, int):
        raise ValueError(f"min width must be a positive integer, not {min_width!r}")
    if min_width < 1:
        raise ValueError(f"min width must be a positive integer, not {min_width}")
    if max_width is not None and min_width > max_width:
        raise ValueError(
            f"min width {min_width} is greater than max width {max_width}"
        )


def truncate(cell: str, max_width: int) -> str:
    """Return cell cut to at most max_width columns, ending in an ellipsis.

    A cell that already fits is returned as it is.
    """
    if display_width(cell) <= max_width:
        return cell
    kept = ""
    for char in cell:
        if display_width(kept + char) > max_width - 1:
            break
        kept += char
    kept = kept.rstrip(" \t")
    # Half an escape pair would escape whatever comes next: drop the backslash.
    if (len(kept) - len(kept.rstrip("\\"))) % 2:
        kept = kept[:-1]
    return kept + ELLIPSIS


_cut_to_width = truncate  # format_table has an option called truncate


def check_truncate(length):
    """Raise ValueError unless length is None or a positive integer."""
    if length is None:
        return
    if isinstance(length, bool) or not isinstance(length, int) or length < 1:
        raise ValueError(
            f"truncate length must be a positive integer, not {length!r}"
        )


def check_max_rows(count):
    """Raise ValueError unless count is None or an integer that is 0 or more."""
    if count is None:
        return
    if isinstance(count, bool) or not isinstance(count, int) or count < 0:
        raise ValueError(
            f"max rows must be an integer that is 0 or more, not {count!r}"
        )


def check_skip_rows(count):
    """Raise ValueError unless count is None or an integer that is 0 or more."""
    if count is None:
        return
    if isinstance(count, bool) or not isinstance(count, int) or count < 0:
        raise ValueError(
            f"skip rows must be an integer that is 0 or more, not {count!r}"
        )


def truncate_chars(cell: str, length: int) -> str:
    """Return cell cut to length characters, the last of them an ellipsis.

    A cell longer than length keeps its first length - 1 characters and ends
    in an ellipsis; a cell of length characters or fewer is returned as it
    is. Characters are counted, not the columns they take.
    """
    if len(cell) <= length:
        return cell
    return cell[: length - 1] + ELLIPSIS


_NUMBER = re.compile(r"[+-]?(\d+(\.\d*)?|\.\d+)([eE][+-]?\d+)?")


def check_sort(sort):
    """Raise ValueError unless sort is None or a positive integer."""
    if sort is None:
        return
    if isinstance(sort, bool) or not isinstance(sort, int) or sort < 1:
        raise ValueError(f"sort column must be a positive integer, not {sort!r}")


def check_reverse(reverse, sort):
    """Raise ValueError if reverse is asked for without a sort column."""
    if reverse and sort is None:
        raise ValueError("reverse needs a sort column")


def check_sort_desc(sort_desc, sort=None, reverse=False):
    """Raise ValueError unless sort_desc is None or a positive integer.

    It cannot be given together with sort or reverse either: it stands for
    the two of them.
    """
    if sort_desc is None:
        return
    if (
        isinstance(sort_desc, bool)
        or not isinstance(sort_desc, int)
        or sort_desc < 1
    ):
        raise ValueError(
            f"sort desc column must be a positive integer, not {sort_desc!r}"
        )
    if sort is not None:
        raise ValueError("sort desc cannot be combined with sort")
    if reverse:
        raise ValueError("sort desc cannot be combined with reverse")


def sort_rows(
    rows: list[list[str]], column: int, reverse: bool = False
) -> list[list[str]]:
    """Return rows ordered by the cell at index column, smallest first.

    The cells are compared as numbers when every one of them is a number
    (digits with an optional sign, decimal point and exponent), and as text,
    by code point, otherwise. Rows that compare equal keep their order.

    With reverse, the largest comes first, by the same comparison; rows that
    compare equal still keep their order.
    """
    cells = [row[column] for row in rows]
    if all(_NUMBER.fullmatch(cell) for cell in cells):
        return sorted(rows, key=lambda row: Decimal(row[column]), reverse=reverse)
    return sorted(rows, key=lambda row: row[column], reverse=reverse)


HEADER_CASES = ("upper", "lower", "title")

_WORD = re.compile(r"[^\W_]+(?:['\u2019][^\W_]+)*")


def check_header_case(header_case):
    """Raise ValueError unless header_case is None, upper, lower or title."""
    if header_case is not None and header_case not in HEADER_CASES:
        raise ValueError(
            f"invalid header case {header_case!r}: use upper, lower or title"
        )


def change_case(cell: str, case: str) -> str:
    """Return cell in upper, lower or title case.

    Title case gives every word a capital first letter and makes its other
    letters small. A word is a run of letters and digits, and an apostrophe
    inside it does not end it, so "don't" becomes "Don't".
    """
    check_header_case(case)
    if case == "upper":
        return cell.upper()
    if case == "lower":
        return cell.lower()
    return _WORD.sub(lambda word: word[0][0].title() + word[0][1:].lower(), cell)


ALIGNMENTS = {"left": ":---", "right": "---:", "center": ":---:", "centre": ":---:"}


def parse_align(value: str) -> list[str]:
    """Turn "left,right,center" into a list of alignments, one per column.

    Raise ValueError, naming the bad entry, for anything that is not left,
    right or center (centre is accepted too).
    """
    names = [name.strip().lower() for name in value.split(",")]
    for name in names:
        if name not in ALIGNMENTS:
            raise ValueError(
                f"invalid alignment {name!r}: use left, right or center, "
                "separated by commas"
            )
    return names


def parse_columns(value: str) -> list[int]:
    """Turn "1,3" into a list of 1-based column numbers, in the order given.

    Raise ValueError, naming the bad entry, for anything that is not a
    positive whole number, an empty entry or an empty list included.
    """
    columns = []
    for entry in value.split(","):
        entry = entry.strip()
        if not (entry.isascii() and entry.isdigit()) or int(entry) < 1:
            raise ValueError(
                f"invalid column {entry!r}: use column numbers counted from 1, "
                "separated by commas"
            )
        columns.append(int(entry))
    return columns


def check_columns(columns):
    """Raise ValueError unless columns is None or a list of positive integers.

    An empty list is refused: a table needs at least one column.
    """
    if columns is None:
        return
    if isinstance(columns, (str, bytes)) or not columns:
        raise ValueError(
            f"columns must be a list of positive integers, not {columns!r}"
        )
    for column in columns:
        if isinstance(column, bool) or not isinstance(column, int) or column < 1:
            raise ValueError(
                f"column must be a positive integer, not {column!r}"
            )


class NoSuchColumnError(ValueError):
    """A column was asked for that the table does not have.

    column is the 1-based number asked for and columns the table's number of
    columns.
    """

    def __init__(self, column: int, columns: int):
        self.column = column
        self.columns = columns
        noun = "column" if columns == 1 else "columns"
        self.detail = f"has only {columns} {noun}, so there is no column {column}"
        super().__init__(f"the table {self.detail}")


class RowTooLongError(ValueError):
    """A row has more cells than the table's header.

    row is the row's index in the table's lines (the header is 0), cells its
    number of cells and columns the header's.
    """

    def __init__(self, row: int, cells: int, columns: int):
        self.row = row
        self.cells = cells
        self.columns = columns
        self.detail = f"has {cells} cells, but the header has only {columns}"
        super().__init__(f"line {row + 1} of the table {self.detail}")


_BLOCK_START = re.compile(
    r"[-+*](\s|$)|#{1,6}(\s|$)|\d{1,9}[.)](\s|$)|[>]|[<]|`{3}|~{3}|\[[^\]]*\]:"
)


def _starts_block(cell: str) -> bool:
    """Say whether a line starting with cell would open another Markdown block.

    That is a list item, a heading, a block quote, a fenced code block, an
    HTML block or a link reference definition: such a row needs its leading
    pipe to stay a table row.
    """
    return bool(_BLOCK_START.match(cell))


_TICKS = re.compile(r"`+")
# A backslash escapes the character after it, a backtick included: such a
# backtick opens no code span.
_ESCAPE_OR_TICKS = re.compile(r"\\.|`+")


def strip_code(cell: str) -> str:
    """Return cell without the backticks around its inline code spans.

    A code span starts at a run of backticks and ends at the next run of the
    same length; its text is kept and the two runs go. As Markdown does when
    it reads a span, one space is dropped from each end of a text that has
    one at both ends and is not all spaces, so "`` a`b ``" gives "a`b".
    Backticks that close nothing, or that a backslash escapes, are kept, and
    so is everything outside the spans.
    """
    pieces = []
    position = 0
    while True:
        opener = None
        for token in _ESCAPE_OR_TICKS.finditer(cell, position):
            if token[0][0] == "`":
                opener = token
                break
        if opener is None:
            break
        closer = None
        for run in _TICKS.finditer(cell, opener.end()):
            if len(run[0]) == len(opener[0]):
                closer = run
                break
        if closer is None:
            pieces.append(cell[position:opener.end()])
            position = opener.end()
            continue
        code = cell[opener.end():closer.start()]
        if code[:1] == " " == code[-1:] and code.strip(" "):
            code = code[1:-1]
        pieces.append(cell[position:opener.start()] + code)
        position = closer.end()
    pieces.append(cell[position:])
    return "".join(pieces)


_ESCAPE_TICKS_OR_STARS = re.compile(r"\\.|`+|[*]+")


def _strip_bold_once(cell: str) -> str:
    """Return cell without the markers of the bold spans found in one pass."""
    # The runs of two or more asterisks that are neither escaped nor inside
    # a code span: only these can mark bold text.
    runs = []
    position = 0
    while True:
        token = _ESCAPE_TICKS_OR_STARS.search(cell, position)
        if token is None:
            break
        position = token.end()
        if token[0][0] == "`":
            for run in _TICKS.finditer(cell, token.end()):
                if len(run[0]) == len(token[0]):
                    position = run.end()
                    break
        elif token[0][0] == "*" and len(token[0]) >= 2:
            runs.append(token.span())
    pieces = []
    position = 0
    index = 0
    while index < len(runs):
        start, end = runs[index]
        index += 1
        if end == len(cell) or cell[end].isspace():
            continue  # no text right after it: it opens nothing
        for other in range(index, len(runs)):
            closer_start, closer_end = runs[other]
            if not cell[closer_start - 1].isspace():
                break
        else:
            break  # nothing closes this run, so nothing closes a later one
        # Whole pairs of asterisks go; an odd one is emphasis and stays.
        gone = min(end - start, closer_end - closer_start) // 2 * 2
        pieces.append(cell[position:start])
        pieces.append(cell[start + gone:closer_end - gone])
        position = closer_end
        index = other + 1
    pieces.append(cell[position:])
    return "".join(pieces)


def strip_bold(cell: str) -> str:
    """Return cell without the ** markers around its bold text.

    Bold text starts at a run of two or more asterisks with text right after
    it and ends at the next such run with text right before it; the text is
    kept and the two asterisks go from each end, so "**a** b" gives "a b".
    A third asterisk is emphasis and stays: "***a***" gives "*a*". Asterisks
    that close nothing, that have a space where the text should be, that a
    backslash escapes or that are inside a code span are kept, and so is
    everything outside the bold text. Bold marked with underscores is left
    alone. The result has no bold text left in it.
    """
    while True:
        stripped = _strip_bold_once(cell)
        if stripped == cell:
            return cell
        cell = stripped


def is_empty_row(
    line: str, *, strip_code: bool = False, strip_bold: bool = False
) -> bool:
    """Say whether every cell of the table row line is empty.

    A cell is empty when it holds nothing or only white space of any kind. A
    line with no cell at all counts as empty too. With strip_code, a cell is
    judged by what is left of it without its code spans' backticks, and with
    strip_bold without its bold text's asterisks, which go first.
    """
    cells = _split_row(line)
    if strip_bold:
        cells = [_strip_bold(cell) for cell in cells]
    if strip_code:
        cells = [_strip_code(cell) for cell in cells]
    return not any(cell.strip() for cell in cells)


_strip_code = strip_code  # format_table has an option called strip_code
_strip_bold = strip_bold  # and one called strip_bold


def check_compact(compact, min_width=None):
    """Raise ValueError when compact is asked for together with min_width."""
    if compact and min_width is not None:
        raise ValueError("compact cannot be combined with min width")


def format_table(
    lines: list[str],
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
) -> list[str]:
    """Align a header, delimiter row, and optional body, without line endings.

    align, if given, is a list of "left", "right" or "center", one per column
    from the first: it replaces those columns' alignment. Columns beyond the
    list keep the alignment of the table's own delimiter row, and entries
    beyond the table's last column are ignored. An unknown name raises
    ValueError.

    With max_width, a cell wider than that many columns is cut and ends in an
    ellipsis, so that no cell is wider than max_width.

    With min_width, every column is at least that many columns wide, even
    when all its cells are shorter; a column already wider is unchanged. A
    min_width greater than max_width raises ValueError.

    With sort, a 1-based column number, the body rows are ordered by their
    cell in that column as sort_rows does, on the cells as they are before
    max_width cuts them. A table with fewer columns than sort keeps its rows
    in their order. With reverse as well, the order is largest first; reverse
    without sort raises ValueError.

    With sort_desc, a 1-based column number, the body rows are ordered by
    that column largest first: it is sort with reverse, under one name, and
    all said of them holds for it. With sort or reverse as well it raises
    ValueError, and so does anything but a positive integer.

    With header_case, "upper", "lower" or "title", the header's cells are
    rewritten in that case as change_case does, before max_width cuts them.
    The other rows keep their text. Any other value raises ValueError.

    With compact, no cell is padded: each is written as it is with one space
    on either side, and the delimiter row's cells are "---", ":--", "--:" or
    ":-:" as the column's alignment says. Compact with min_width raises
    ValueError, since the two ask for opposite things.

    With outer_pipes false, the rows are written without their leading and
    trailing pipe, and without trailing spaces. A pipe is kept, on every row
    of the table, where the table would read differently without it: the
    leading one when the table has one column, when a row's first cell is
    empty or would start with whitespace of any kind (a non-breaking space,
    say), or when it starts like another Markdown block (see _starts_block);
    the trailing one when a row's last cell is empty or ends with whitespace
    other than its padding.

    With strip, every kind of white space is removed from both ends of each
    cell, not only the spaces and tabs that are always removed: a no-break or
    ideographic space, for one. This is done first (only strip_bold and
    strip_code are done before it), so sorting, max_width and
    the column widths see the stripped cells. Spaces inside a cell are kept.

    With drop_empty_rows, a body row whose cells are all empty (see
    is_empty_row) is left out, so the result can have fewer lines than lines.
    The header and the delimiter row are always kept. A row with more cells
    than the header is still refused, empty or not. A row is judged by all
    its cells, before columns chooses among them.

    With columns, a list of 1-based column numbers, the table is written
    with only those columns, in the order the list gives them; a number given
    twice gives its column twice. Each kept column brings its alignment with
    it. This is done right after strip, so align, sort, max_width and the
    rest see the table that is left: align's first entry and sort's 1 are the
    first column kept. A number greater than the table's number of columns
    raises NoSuchColumnError; an empty list, or an entry that is not a
    positive integer, raises ValueError.

    With number_rows, the table gains a new first column whose header is "#"
    and whose body cells number the body rows from 1, in the order they are
    written: after drop_empty_rows and sort. Its delimiter cell is plain
    dashes. The column is added last, so the numbers of align, sort and
    columns still count the table's own columns, and header_case and
    max_width leave it alone; min_width widens it like any other.

    With transpose, the table's rows and columns change places: the header
    row becomes the first column, and the first column the header row, so a
    table of n columns and m body rows comes out with m + 1 columns and n - 1
    body rows, and the result can have more or fewer lines than lines. The
    alignments belonged to the old columns and go: every new column's
    delimiter cell is plain dashes. This is done right after columns, on the
    rows drop_empty_rows left, so align, sort, header_case, max_width and the
    rest see the transposed table: align's entries and sort's number count
    its columns, and header_case changes its header, the old first column.

    With truncate, a positive integer, a cell longer than that many
    characters is cut to its first truncate - 1 characters plus an ellipsis,
    as truncate_chars does, so it is truncate characters long; a shorter
    cell is unchanged. The header's cells are cut like the body's. It counts
    characters where max_width counts columns, and is done where max_width
    is, just before it: after sort and header_case, which see the whole
    cells, and before number_rows, whose column it leaves alone. Anything
    but a positive integer raises ValueError.

    With strip_code, the backticks around the inline code spans of the
    header's and the body's cells are removed and the code's text kept, as
    strip_code does; spaces and tabs this leaves at a cell's ends go too.
    This is done before anything else but strip_bold, strip included, so
    every other option and the column widths see the cells without those
    backticks.

    With max_rows, an integer that is 0 or more, only the first max_rows
    body rows are written, so the result can have fewer lines than lines; a
    table with no more body rows than that is unchanged, and 0 leaves the
    header and the delimiter row alone. The rows are counted as they are
    written: after drop_empty_rows, transpose and sort, so with sort they are
    the smallest (or largest) max_rows rows. The column widths and
    number_rows see only the rows kept. A row with more cells than the
    header is still refused, kept or not. Anything but such an integer
    raises ValueError.

    With strip_bold, the ** markers around the bold text of the header's
    and the body's cells are removed and the text kept, as strip_bold does.
    This is done before anything else, strip_code included, so asterisks
    inside a code span stay even when strip_code then takes its backticks,
    and every other option and the column widths see the cells without
    those markers.

    With skip_rows, an integer that is 0 or more, the first skip_rows body
    rows are left out, so the result can have fewer lines than lines; 0
    leaves the table whole, and a table with no more body rows than that
    keeps only its header and delimiter row. The rows are counted as they
    are written: after drop_empty_rows, transpose and sort. It is done just
    before max_rows, which then counts the rows that are left: skip_rows 2
    with max_rows 3 writes the third to the fifth row. The column widths and
    number_rows see only the rows kept. A row with more cells than the
    header is still refused, kept or not. Anything but such an integer
    raises ValueError.

    The header sets the number of columns. A row with fewer cells gains empty
    ones; a row with more raises RowTooLongError, which names the row.
    """
    check_max_width(max_width)
    check_truncate(truncate)
    check_min_width(min_width, max_width)
    check_sort(sort)
    check_reverse(reverse, sort)
    check_sort_desc(sort_desc, sort, reverse)
    if sort_desc is not None:
        sort, reverse = sort_desc, True
    check_header_case(header_case)
    check_compact(compact, min_width)
    check_columns(columns)
    check_max_rows(max_rows)
    check_skip_rows(skip_rows)
    rows = [_split_row(line) for line in lines]
    if strip_bold:
        for row in (rows[0], *rows[2:]):
            row[:] = [_strip_bold(cell) for cell in row]
    if strip_code:
        for row in (rows[0], *rows[2:]):
            row[:] = [_strip_code(cell).strip(" \t") for cell in row]
    if strip:
        rows = [[cell.strip() for cell in row] for row in rows]
    markers = rows[1]
    column_count = len(rows[0])
    for index, row in enumerate(rows):
        if len(row) > column_count:
            raise RowTooLongError(index, len(row), column_count)
    if drop_empty_rows:
        rows[2:] = [row for row in rows[2:] if any(cell.strip() for cell in row)]
    markers.extend(["---"] * (column_count - len(markers)))
    for row in rows[2:]:
        row.extend([""] * (column_count - len(row)))
    if columns is not None:
        for column in columns:
            if column > column_count:
                raise NoSuchColumnError(column, column_count)
        rows = [[row[column - 1] for column in columns] for row in rows]
        markers = rows[1]
        column_count = len(columns)
    if transpose and column_count:
        turned = [list(cells) for cells in zip(rows[0], *rows[2:])]
        column_count = len(rows) - 1
        rows = [turned[0], ["---"] * column_count, *turned[1:]]
        markers = rows[1]
    for column, name in enumerate(align or []):
        if name not in ALIGNMENTS:
            raise ValueError(
                f"invalid alignment {name!r}: use left, right or center"
            )
        if column < column_count:
            markers[column] = ALIGNMENTS[name]
    if sort is not None and sort <= column_count:
        rows[2:] = sort_rows(rows[2:], sort - 1, reverse)
    if skip_rows is not None:
        del rows[2:2 + skip_rows]
    if max_rows is not None:
        del rows[2 + max_rows:]
    if header_case is not None:
        rows[0] = [change_case(cell, header_case) for cell in rows[0]]
    data = [rows[0], *rows[2:]]
    for row in data:
        if truncate is not None:
            row[:] = [truncate_chars(cell, truncate) for cell in row]
        if max_width is not None:
            row[:] = [_cut_to_width(cell, max_width) for cell in row]
    if number_rows:
        rows[0].insert(0, "#")
        markers.insert(0, "---")
        for number, row in enumerate(rows[2:], start=1):
            row.insert(0, str(number))
        column_count += 1

    for column, marker in enumerate(markers):
        left = ":" if marker.startswith(":") else ""
        right = ":" if marker.endswith(":") else ""
        if compact:
            markers[column] = (left or "-") + "-" + (right or "-")
            continue
        narrowest = max(3 + len(left) + len(right), min_width or 0)
        width = max(narrowest, max(display_width(row[column]) for row in data))
        markers[column] = left + "-" * (width - len(left) - len(right)) + right
        for row in data:
            row[column] = _pad(row[column], width, marker)

    if outer_pipes:
        return ["| " + " | ".join(row) + " |" for row in rows]
    # Whitespace of any kind, such as a non-breaking space, counts: a reader
    # that strips the line would take it for the space outside the table.
    leading = (
        column_count == 1
        or any(row[0][:1] == "" or row[0][:1].isspace() for row in rows)
        or any(_starts_block(row[0]) for row in data)
    )
    trailing = any(row[-1].rstrip(" ")[-1:].strip() == "" for row in data)
    return [
        (("| " if leading else "") + " | ".join(row) + (" |" if trailing else ""))
        .rstrip(" ")
        for row in rows
    ]
