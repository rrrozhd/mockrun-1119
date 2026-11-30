"""Format the lines of one Markdown pipe table."""

import re
import unicodedata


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


def format_table(lines: list[str], align=None) -> list[str]:
    """Align a header, delimiter row, and optional body, without line endings.

    align, if given, is a list of "left", "right" or "center", one per column
    from the first: it replaces those columns' alignment. Columns beyond the
    list keep the alignment of the table's own delimiter row, and entries
    beyond the table's last column are ignored. An unknown name raises
    ValueError.
    """
    rows = [_split_row(line) for line in lines]
    markers = rows[1]
    column_count = max(map(len, rows))
    markers.extend(["---"] * (column_count - len(markers)))
    for column, name in enumerate(align or []):
        if name not in ALIGNMENTS:
            raise ValueError(
                f"invalid alignment {name!r}: use left, right or center"
            )
        if column < column_count:
            markers[column] = ALIGNMENTS[name]
    data = [rows[0], *rows[2:]]
    for row in data:
        row.extend([""] * (column_count - len(row)))

    for column, marker in enumerate(markers):
        left = ":" if marker.startswith(":") else ""
        right = ":" if marker.endswith(":") else ""
        min_width = 3 + len(left) + len(right)
        width = max(min_width, max(display_width(row[column]) for row in data))
        markers[column] = left + "-" * (width - len(left) - len(right)) + right
        for row in data:
            row[column] = _pad(row[column], width, marker)

    return ["| " + " | ".join(row) + " |" for row in rows]
