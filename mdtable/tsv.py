"""Turn tab-separated text into a Markdown pipe table."""

import re

from .format import NoSuchColumnError, format_table

# A pipe, with the backslashes right before it: all of them must be doubled,
# or the last would escape the backslash that escapes the pipe.
_PIPE = re.compile(r"(\\*)[|]")


def escape_cell(cell: str) -> str:
    """Return cell with every pipe escaped, so it cannot end the cell.

    Backslashes right before a pipe are doubled, so they stay literal
    backslashes instead of escaping the pipe's own backslash.
    """
    return _PIPE.sub(lambda match: match[1] * 2 + "\\|", cell)


def tsv_to_table(text: str, align=None, **options) -> str:
    """Return the Markdown table for tab-separated text.

    Each line is a row and each tab starts a new cell; the first line is the
    header. Lines that are empty or hold only spaces are skipped, wherever
    they are. Text with no other line gives an empty string.

    align and the keyword options are those of format_table, which lines the
    table up.

    Every line of the result ends as the header line did, with "\\r\\n" or
    with "\\n", also when the text's last line had no line ending. A byte
    order mark at the start is dropped.

    A row with fewer cells than the header gains empty ones; a row with more
    raises ValueError, whose message gives the row's line number in text.
    So does a columns option that asks for a column the header does not have,
    with the header's line number.
    """
    if text.startswith("\ufeff"):
        text = text[1:]
    ending = None
    header_line = None
    rows = []
    for number, line in enumerate(text.split("\n"), start=1):
        body = line[:-1] if line.endswith("\r") else line
        if not body.strip(" "):
            continue
        if ending is None:
            ending = line[len(body):] + "\n"
            header_line = number
        cells = [escape_cell(cell) for cell in body.split("\t")]
        if rows and len(cells) > len(rows[0]):
            raise ValueError(
                f"line {number}: table row has {len(cells)} cells, "
                f"but the header has only {len(rows[0])}"
            )
        rows.append(cells)
    if not rows:
        return ""
    rows.insert(1, ["---"] * len(rows[0]))
    lines = ["| " + " | ".join(row) + " |" for row in rows]
    try:
        table = format_table(lines, align, **options)
    except NoSuchColumnError as error:
        raise ValueError(f"line {header_line}: table {error.detail}") from None
    return "".join(row + ending for row in table)
