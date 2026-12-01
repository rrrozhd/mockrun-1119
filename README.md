# mdtable

`mdtable` lines up the columns of Markdown pipe tables. It pads every cell to
its column's width, keeps and obeys the alignment row (`:---` left, `:---:`
centre, `---:` right), and leaves everything outside a table exactly as it
was, including line endings and tables inside fenced code blocks.

## Requirements

Python 3.9 or newer, and only its standard library; there is nothing to
install.

## Usage

Run it from the repository's root.

Format a file and write the result to stdout:

```sh
python3 -m mdtable notes.md
```

Read from stdin instead:

```sh
python3 -m mdtable < notes.md
```

Check whether files are already formatted, without writing anything:

```sh
python3 -m mdtable --check notes.md docs/*.md
```

Show what formatting would change, still without writing anything:

```sh
python3 -m mdtable --check --diff notes.md docs/*.md
```

`--diff` goes with `--check`; on its own it is wrong usage (exit code 2). For
each input that is not formatted it prints a unified diff to stdout, from the
input as it is to its formatted form, with the file's name (or `stdin`) in
both header lines. Formatted inputs print nothing. The "is not formatted"
lines still go to stderr and the exit codes are those of `--check`. The diff
shows the result of the other options, such as `--align` and `--max-width`.
Line endings are kept as they are, and a last line without a newline is
marked with `\ No newline at end of file`. For example:

```diff
--- notes.md
+++ notes.md
@@ -1,5 +1,5 @@
 # Stock
 
-|Fruit|Count|
-|---|--:|
-|Apple|14|
+| Fruit | Count |
+| ----- | ----: |
+| Apple |    14 |
```

Check without printing anything, for scripts that only need the exit code:

```sh
python3 -m mdtable --check --quiet notes.md docs/*.md
```

`--quiet` goes with `--check`; on its own it is wrong usage (exit code 2), and
so is giving it with `--diff` or `--stats`. No "is not formatted" lines are printed: the
exit code alone tells the result, 0 when every input is formatted and 1 when
one is not. A file that cannot be read or formatted is still reported on
stderr (exit code 2).

Print the version:

```sh
python3 -m mdtable --version
```

Cut long cells so that no cell is wider than 20 columns:

```sh
python3 -m mdtable --max-width 20 notes.md
```

`--max-width N` shortens every cell wider than `N` columns, header cells
included, and ends it with an ellipsis (`…`), so the cut cell takes at most
`N` columns. Width is counted as for padding, so a wide character is never
split. Cells that fit are left alone, and without the option nothing is cut.
`N` must be a positive whole number; anything else is wrong usage (exit code
2). It works with `--check` and `--write` too. For example, with
`--max-width 12`:

```markdown
| Name | Note |
|---|---|
| mdtable | lines up the columns of tables |
| 東京タワー | 東京都港区芝公園にある |
```

becomes

```markdown
| Name       | Note         |
| ---------- | ------------ |
| mdtable    | lines up th… |
| 東京タワー | 東京都港区…  |
```

Make every column at least 8 columns wide:

```sh
python3 -m mdtable --min-width 8 notes.md
```

`--min-width N` pads every column of every table to at least `N` columns,
even when all its cells are shorter; the alignment row's dashes fill the
wider column, and the cells are padded as the column's alignment says. A
column that is already wider is unchanged. Width is counted as for padding.
`N` must be a positive whole number, and not greater than `--max-width` when
both are given; anything else is wrong usage (exit code 2). It works with
`--align`, `--max-width`, `--check` and `--write` too. For example, with
`--min-width 8`:

```markdown
| Item | Qty |
|---|--:|
| Watermelon | 2 |
| Fig | 12000 |
```

becomes

```markdown
| Item       |      Qty |
| ---------- | -------: |
| Watermelon |        2 |
| Fig        |    12000 |
```

Sort the rows of every table by its second column:

```sh
python3 -m mdtable --sort 2 notes.md
```

`--sort N` orders each table's body rows by their cell in column `N`, counted
from 1, smallest first. The header and the alignment row stay on top. When
every body cell in that column is a number (digits with an optional sign,
decimal point and exponent, such as `12`, `-3.5` or `1e3`), the rows are
ordered by value; otherwise, also when one cell is empty or carries a unit or
a thousands separator, they are ordered as text, character by character, so
upper case comes before lower case. Rows whose cells are equal keep their
order. A table with fewer than `N` columns is formatted but its rows are not
reordered. `N` must be a positive whole number; anything else is wrong usage
(exit code 2). It combines with `--reverse`, `--align`, `--max-width` (the rows are ordered
by the whole cell, not the cut one), `--min-width`, `--check` (a table whose rows are out of
order is not formatted) and `--write`. With `--sort 2`, this table

```markdown
| Item | Qty |
|---|--:|
| Watermelon | 2 |
| Fig | 12000 |
| Apple | 14 |
```

becomes

```markdown
| Item       |   Qty |
| ---------- | ----: |
| Watermelon |     2 |
| Apple      |    14 |
| Fig        | 12000 |
```

Sort the other way round, largest first:

```sh
python3 -m mdtable --sort 2 --reverse notes.md
```

`--reverse` goes with `--sort`; on its own it is wrong usage (exit code 2).
The rows are compared exactly as `--sort` compares them, as numbers or as
text, and written largest first. Rows whose cells are equal still keep their
order, and the header and the alignment row stay on top. With
`--sort 2 --reverse`, the table above becomes

```markdown
| Item       |   Qty |
| ---------- | ----: |
| Fig        | 12000 |
| Apple      |    14 |
| Watermelon |     2 |
```

Sort the rows of every table by its second column, largest first, with one
option:

```sh
python3 -m mdtable --sort-desc 2 notes.md
```

`--sort-desc N` orders each table's body rows by their cell in column `N`,
counted from 1, largest first: it does what `--sort N --reverse` does. The
header and the alignment row stay on top. When every body cell in that column
is a number, the rows are ordered by value; otherwise they are ordered as
text, character by character, as `--sort` tells them apart. Rows whose cells
are equal keep their order, and a table with fewer than `N` columns is
formatted but its rows are not reordered. `N` must be a positive whole
number, and `--sort-desc` stands for `--sort` and `--reverse`, so giving it
with either of them is wrong usage (exit code 2). It combines with the other
options as `--sort` does, `--tabs`, `--check` (a table whose rows are out of
order is not formatted), `--diff` and `--write` among them. With
`--sort-desc 2`, this table

```markdown
| Item | Qty |
|---|--:|
| Watermelon | 2 |
| Fig | 12000 |
| Apple | 14 |
```

becomes

```markdown
| Item       |   Qty |
| ---------- | ----: |
| Fig        | 12000 |
| Apple      |    14 |
| Watermelon |     2 |
```

Write every table's header in upper case:

```sh
python3 -m mdtable --header-case upper notes.md
```

`--header-case` takes `upper`, `lower` or `title` and rewrites the cells of
each table's header row in that case. The alignment row and the body rows keep
their text; their padding follows the header's new width when that changes
(`straße` in upper case is `STRASSE`). `title` gives every word a capital
first letter and makes its other letters small: a word is a run of letters
and digits, an apostrophe inside it does not end it (`don't` becomes
`Don't`), and anything else does (`unit-price` becomes `Unit-Price`). Any
other value is wrong usage (exit code 2). The case is changed before
`--max-width` cuts the cell, and it combines with `--align`, `--min-width`,
`--sort`, `--check` (a table whose header is in another case is not
formatted), `--diff` and `--write`. With `--header-case title`, this table

```markdown
| item NAME | unit-price |
|---|--:|
| fig | 0.40 |
| apple | 1.20 |
```

becomes

```markdown
| Item Name | Unit-Price |
| --------- | ---------: |
| fig       |       0.40 |
| apple     |       1.20 |
```

`--upper-header` is a short way to write `--header-case upper`:

```sh
python3 -m mdtable --upper-header notes.md
```

It takes no value and does just what `--header-case upper` does, with the
same options. Given together with `--header-case`, `--upper-header` wins:
`--upper-header --header-case lower` writes the headers in upper case.

`--lower-header` is a short way to write `--header-case lower`:

```sh
python3 -m mdtable --lower-header notes.md
```

It takes no value and does just what `--header-case lower` does, with the
same options: only the header cells change, the alignment row and the body
rows keep their text. Given together with `--header-case`, `--lower-header`
wins: `--lower-header --header-case upper` writes the headers in lower case.
`--lower-header` together with `--upper-header` is wrong usage (exit code 2).

Write tables without padding:

```sh
python3 -m mdtable --compact notes.md
```

`--compact` writes every table with no padding: each cell is its own text
with one space on either side, whatever the width of the other cells in its
column, and the alignment row's cells are exactly `---`, `:--`, `--:` or
`:-:`, as the column's alignment says. An empty cell is written as the two
spaces between its pipes. It combines with `--align`, `--max-width`, `--sort`,
`--reverse`, `--header-case`, `--check` (a padded table is then not
formatted), `--diff` and `--write`. `--compact` and `--min-width` ask for
opposite things, so giving both is wrong usage (exit code 2). Without
`--compact` the output is padded as before. With `--compact`, this table

```markdown
| Item       |  Qty  |
| :--------- | :---: |
| Watermelon |   2   |
| Fig        | 12000 |
```

becomes

```markdown
| Item | Qty |
| :-- | :-: |
| Watermelon | 2 |
| Fig | 12000 |
```

Write tables without the pipes at the ends of their rows:

```sh
python3 -m mdtable --no-outer-pipes notes.md
```

`--no-outer-pipes` writes every row of every table, the header and the
alignment row included, without its leading and trailing pipe and without
spaces at its end. The result is still a table, and formatting it again with
the option changes nothing; without the option it gets its pipes back. A pipe
stays where the table would not read the same without it, and then on every
row of that table:

- the leading pipe, when the table has only one column (a row needs at least
  one pipe), when a row's first cell is empty or starts with a space of
  another kind (such as a non-breaking space, a common way to write a blank
  header cell), when the first column is padded on the left (a right-aligned
  or centred first column whose cells differ in width), or when a first cell
  starts like another Markdown block (a list item such as `- x` or `1. x`, a
  `#` heading, a `>` quote, a code fence, an HTML tag or a link definition);
- the trailing pipe, when a row's last cell is empty, which includes a row
  with fewer cells than the header, or ends with a space of another kind.

It combines with `--align`, `--max-width`, `--min-width`, `--compact`,
`--sort`, `--reverse`, `--header-case`, `--strip`, `--tabs`, `--check` (a
table with outer pipes it does not need is then not formatted), `--diff` and
`--write`. With `--no-outer-pipes`, this table

```markdown
| Item | Qty |
|---|--:|
| Watermelon | 2 |
| Fig | 12000 |
```

becomes

```markdown
Item       |   Qty
---------- | ----:
Watermelon |     2
Fig        | 12000
```

Remove every kind of white space from the ends of each cell:

```sh
python3 -m mdtable --strip notes.md
```

Spaces and tabs at either end of a cell are always dropped. `--strip` also
drops the other kinds of white space there, such as a no-break space
(U+00A0), a thin space or an ideographic space (U+3000), which otherwise
count as part of the cell and widen its column. It is done before anything
else, so the columns are as wide as the stripped cells, `--sort` orders them
and `--max-width` cuts them. Spaces inside a cell are kept as they are, runs
of them too, and so are characters that take no room, such as a zero-width
space. It combines with `--align`, `--max-width`, `--min-width`, `--sort`,
`--reverse`, `--header-case`, `--compact`, `--tabs`, `--check` (a table with
such white space at a cell's end is then not formatted), `--diff` and
`--write`. Without `--strip` the output is as before. With `--strip`, this
table, whose `Fig` has a no-break space on either side and whose `12000` has
an ideographic space after it,

```markdown
| Item | Qty |
|---|--:|
| Watermelon | 2 |
|  Fig  | 12000　 |
```

becomes

```markdown
| Item       |   Qty |
| ---------- | ----: |
| Watermelon |     2 |
| Fig        | 12000 |
```

Remove the backticks around inline code in the cells:

```sh
python3 -m mdtable --strip-code notes.md
```

`--strip-code` removes the backticks that mark inline code in the cells of
every table, header and body alike, and keeps the code's text: `` `foo` ``
becomes `foo`. A span marked by longer runs of backticks loses them the same
way, with the one space Markdown ignores at each end of such a span, so
``` `` a`b `` ``` becomes ``a`b``. Backticks that close no span, or that a
backslash escapes, are kept, and so is the text outside the spans. It is done
before anything else but `--strip-bold`, `--strip` included, so the columns are as wide as the
cells without their backticks, and `--sort`, `--max-width` and `--truncate`
see those cells. It takes no value and combines with the other options,
among them `--tabs`, `--check` (a table with inline code in a cell is then
not formatted), `--diff` and `--write`. Text outside the tables is untouched,
and without `--strip-code` the output is as before. With `--strip-code`, this
table

```markdown
| `name` | Use |
|---|---|
| `--check` | exit `1` if not formatted |
| plain | no code here |
```

becomes

```markdown
| name    | Use                     |
| ------- | ----------------------- |
| --check | exit 1 if not formatted |
| plain   | no code here            |
```

Remove the `**` around bold text in the cells:

```sh
python3 -m mdtable --strip-bold notes.md
```

`--strip-bold` removes the `**` markers around bold text in the cells of
every table, header and body alike, and keeps the text: `**total**` becomes
`total`. Bold text starts at `**` with text right after it and ends at the
next `**` with text right before it. A third asterisk is emphasis and stays,
so `***a***` becomes `*a*`. Asterisks that close nothing, that have a space
where the text should be (`2 ** 3`), that a backslash escapes or that are
inside inline code are kept, and so is the text outside the bold. It is done
before anything else, `--strip-code` included, so the columns are as wide as
the cells without their markers, and `--sort`, `--max-width` and `--truncate`
see those cells. It takes no value and combines with the other options,
among them `--tabs`, `--check` (a table with bold text in a cell is then not
formatted), `--diff` and `--write`. Text outside the tables is untouched, and
without `--strip-bold` the output is as before. With `--strip-bold`, this
table

```markdown
| **Item** | Qty |
|---|--:|
| **Fig** jam | 2 |
| `a**b**` | **12** |
```

becomes

```markdown
| Item     |  Qty |
| -------- | ---: |
| Fig jam  |    2 |
| `a**b**` |   12 |
```

Leave out the rows that hold nothing:

```sh
python3 -m mdtable --drop-empty-rows notes.md
```

`--drop-empty-rows` leaves out every body row whose cells are all empty or
hold only white space, in every table of the input. A row with anything in
any cell is kept, and so are the header and the alignment row, always: a
table whose body rows are all empty is left with those two. The lines around
the table are untouched. A row with more cells than the header is still
refused, empty or not. With `--columns`, a row is judged by all its cells as
they are in the input, not only by the columns kept. It combines with the other options, `--tabs`,
`--check` (a table with such a row is then not formatted), `--diff` and
`--write` among them. Without `--drop-empty-rows` the output is as before.
With `--drop-empty-rows`, this table

```markdown
| Item | Qty |
|---|--:|
| Watermelon | 2 |
| | |
| Fig | |
|   |   |
```

becomes

```markdown
| Item       |  Qty |
| ---------- | ---: |
| Watermelon |    2 |
| Fig        |      |
```

Number the rows of every table:

```sh
python3 -m mdtable --number-rows notes.md
```

`--number-rows` gives every table of the input a new first column. Its header
is `#`, its alignment row cell is plain dashes, and its body cells number the
table's body rows from 1; each table starts again at 1. The rows are numbered
in the order they are written, so after `--sort` has ordered them and
`--drop-empty-rows` has left some out. The column is added last: the numbers
given to `--align`, `--sort` and `--columns` still count the table's own
columns, and `--header-case` and `--max-width` leave it alone, while
`--min-width` widens it like any other column. With `--no-outer-pipes` the
leading pipe stays, since a row starting with `#` would read as a heading. It
combines with the other options, `--tabs`, `--diff` and `--write` among them.
Every run adds the column, also to a table that already has one, so with
`--check` every input that holds a table is reported as not formatted, and
`--write` is to be run once. Without `--number-rows` the output is as before.
With `--number-rows`, this table

```markdown
| Item | Qty |
|---|--:|
| Watermelon | 2 |
| Fig | 12000 |
| Apple | 14 |
```

becomes

```markdown
| #   | Item       |   Qty |
| --- | ---------- | ----: |
| 1   | Watermelon |     2 |
| 2   | Fig        | 12000 |
| 3   | Apple      |    14 |
```

Keep only some of the columns of every table:

```sh
python3 -m mdtable --columns 1,3 notes.md
```

`--columns LIST` writes every table with only the columns the list names, in
the order it names them: column numbers counted from 1, separated by commas.
`--columns 3,1` gives the third column and then the first, and a number given
twice gives its column twice. Each column keeps its alignment. The list must
hold at least one number and nothing but positive whole numbers; anything
else, such as `0`, `a` or `1,,3`, is wrong usage (exit code 2). A table with
fewer columns than a number in the list is refused: the file is reported with
the line number of the table's header and is not formatted or rewritten, and
the other files are still handled (exit code 2). For example:

```text
mdtable: notes.md: line 6: table has only 2 columns, so there is no column 3
```

The columns are chosen before anything else but `--strip`, so the other
options see the table that is left: the first entry of `--align` and the `1`
of `--sort` are the first column kept, and the columns are as wide as the
cells kept. It combines with `--max-width`, `--min-width`, `--header-case`,
`--compact`, `--no-outer-pipes`, `--tabs`, `--diff` and `--write`, which
removes the other columns from the file. With `--check`, a table with other
columns than the list gives is not formatted. With `--columns 1,3`, this table

```markdown
| Item | Qty | Note |
|---|--:|---|
| Watermelon | 2 | red |
| Fig | 12000 | small |
```

becomes

```markdown
| Item       | Note  |
| ---------- | ----- |
| Watermelon | red   |
| Fig        | small |
```

and with `--columns 3,1`

```markdown
| Note  | Item       |
| ----- | ---------- |
| red   | Watermelon |
| small | Fig        |
```

Swap the rows and columns of every table:

```sh
python3 -m mdtable --transpose notes.md
```

`--transpose` turns every table of the input on its side: the header row
becomes the first column, and the first column becomes the header row. A
table with 3 columns and 2 body rows comes out with 3 columns and 2 body rows
the other way round: one column for the header and one for each body row, and
one row for each column. The table can so take more or fewer lines than it
did; the lines around it are untouched. A row with fewer cells than the
header is first filled up with empty cells, and one with more is still
refused. The alignments belonged to the old columns, so they are not kept:
every column of the new table has plain dashes in its alignment row. It is
done after `--strip`, `--drop-empty-rows` and `--columns`, which choose what
is transposed, and before the other options, which see the new table: the
entries of `--align` and the number of `--sort` count its columns,
`--header-case` changes its header (the old first column), and
`--number-rows` numbers its rows. It combines with `--max-width`,
`--min-width`, `--compact`, `--no-outer-pipes`, `--tabs`, `--diff` and
`--write` too. Every run transposes, also a table that was transposed before
(which turns it back, without its alignments), so with `--check` nearly every
input that holds a table is reported as not formatted, and `--write` is to be
run once. Without `--transpose` the output is as before. With `--transpose`,
this table

```markdown
| Item | Qty | Note |
|---|--:|---|
| Watermelon | 2 | red |
| Fig | 12000 | small |
```

becomes

```markdown
| Item | Watermelon | Fig   |
| ---- | ---------- | ----- |
| Qty  | 2          | 12000 |
| Note | red        | small |
```

Cut long cells to 10 characters:

```sh
python3 -m mdtable --truncate 10 notes.md
```

`--truncate N` shortens every cell longer than `N` characters, header cells
included, to its first `N-1` characters plus an ellipsis (`…`), so the cut
cell is `N` characters long. Cells of `N` characters or fewer are left alone,
and without the option nothing is cut. It counts characters, where
`--max-width` counts the columns they take: a wide character such as `東` is
one character and two columns. With `--truncate 1` a longer cell is the
ellipsis alone. `N` must be a positive whole number; anything else is wrong
usage (exit code 2). The cells are cut after `--sort` has ordered the rows
and `--header-case` has changed the header, both by the whole cells, and the
`#` column of `--number-rows` is left alone. With `--max-width` as well, a
cell is cut to `N` characters first and then to the width. It combines with
the other options, `--tabs`, `--check` (a table with a longer cell is then
not formatted), `--diff` and `--write` among them. With `--truncate 10`, this
table

```markdown
| Name | Note |
|---|---|
| mdtable | lines up the columns of tables |
| 東京タワー | 東京都港区芝公園にある |
```

becomes

```markdown
| Name       | Note                |
| ---------- | ------------------- |
| mdtable    | lines up …          |
| 東京タワー | 東京都港区芝公園に… |
```

Keep only the first 2 body rows of every table:

```sh
python3 -m mdtable --max-rows 2 notes.md
```

`--max-rows N` writes every table of the input with its header, its alignment
row and only its first `N` body rows; the rows after them are left out. A
table with `N` body rows or fewer is unchanged, and `--max-rows 0` leaves
only the header and the alignment row. The lines around the table are
untouched. `N` must be a whole number that is 0 or more; anything else, such
as `-1` or `two`, is wrong usage (exit code 2). The rows are counted as they
are written, so after `--drop-empty-rows` has left some out, after
`--transpose`, and after `--sort` or `--sort-desc` has ordered them:
`--sort-desc 2 --max-rows 3` gives the three rows with the largest second
column. The columns are as wide as the cells kept, and `--number-rows`
numbers the rows kept. A row with more cells than the header is still
refused, also one that would be left out. It combines with the other
options, `--tabs`, `--check` (a table with more than `N` body rows is then
not formatted), `--diff` and `--write` among them. Without `--max-rows` the
output is as before. With `--max-rows 2`, this table

```markdown
| Item | Qty |
|---|--:|
| Watermelon | 2 |
| Fig | 12000 |
| Apple | 14 |
```

becomes

```markdown
| Item       |   Qty |
| ---------- | ----: |
| Watermelon |     2 |
| Fig        | 12000 |
```

Leave out the first 2 body rows of every table:

```sh
python3 -m mdtable --skip-rows 2 notes.md
```

`--skip-rows N` writes every table of the input with its header and its
alignment row but without its first `N` body rows. A table with `N` body rows
or fewer keeps only the header and the alignment row, and `--skip-rows 0`
leaves every row in. The lines around the table are untouched. `N` must be a
whole number that is 0 or more; anything else, such as `-1` or `two`, is
wrong usage (exit code 2). The rows are counted as they are written, so after
`--drop-empty-rows` has left some out, after `--transpose`, and after
`--sort` or `--sort-desc` has ordered them. `--max-rows` counts the rows that
`--skip-rows` leaves: `--skip-rows 2 --max-rows 3` gives the third to the
fifth row. The columns are as wide as the cells kept, and `--number-rows`
numbers the rows kept from 1. A row with more cells than the header is still
refused, also one that would be left out. It combines with the other
options, `--tabs`, `--check` (a table is then not formatted unless `N` is 0
or it has no body rows), `--diff` and `--write` among them. Without
`--skip-rows` the output is as before. With `--skip-rows 2`, this table

```markdown
| Item | Qty |
|---|--:|
| Watermelon | 2 |
| Fig | 12000 |
| Apple | 14 |
```

becomes

```markdown
| Item  |  Qty |
| ----- | ---: |
| Apple |   14 |
```

Turn tab-separated data into a table:

```sh
python3 -m mdtable --tabs data.tsv
```

`--tabs` reads tab-separated lines instead of Markdown, from the file or from
stdin, and prints them as one table. Each line is a row and each tab starts a
new cell; the first line is the header, and an alignment row is added under
it. The table is lined up like any other. A `|` in a cell is written `\|`, so
it stays in its cell. A row with fewer cells than the header is padded with
empty cells, and a row with more is refused with its line number (exit code
2), as in a Markdown table. Lines that are empty or hold only spaces are
skipped, wherever they are, and input with no other line prints nothing.
Spaces at either end of a cell are dropped. The output's lines end as the
header line did (`\r\n` or `\n`), also when the last line of the input had no
line ending. Quotes mean nothing special: a tab always starts a new cell. It
combines with `--align`, `--max-width`, `--min-width`, `--sort`, `--reverse`,
`--header-case` and `--compact`. It prints a new table rather than formatting
a file, so giving it with `--check` or `--write` is wrong usage (exit code 2).
With `--tabs --align left,right`, these lines (the gaps are tabs)

```text
Item	Qty	Note
Watermelon	2	red|green
Fig	12000
```

become

```markdown
| Item       |   Qty | Note       |
| :--------- | ----: | ---------- |
| Watermelon |     2 | red\|green |
| Fig        | 12000 |            |
```

Write every line with the same line ending:

```sh
python3 -m mdtable --end-of-line lf notes.md
```

`--end-of-line` takes `lf` or `crlf` and writes every line of the output with
that ending (`\n` or `\r\n`), whatever endings the input had, inside tables
and outside them. A last line with no ending stays without one. Any other
value is wrong usage (exit code 2). It combines with the other options: with
`--write` a file whose only difference is its line endings is rewritten, with
`--check` such a file is not formatted, and `--diff` shows the lines whose
ending would change. Without `--end-of-line` each line keeps the ending it
had.

Count the tables and how many of them formatting changes:

```sh
python3 -m mdtable --stats notes.md
```

`--stats` prints one more line to stderr when everything else is done: the
number of tables found in the input and the number of them that formatting
changed. A table is changed when any of its lines comes out different, so a
table that is already formatted is found but not changed. What goes to stdout
and the exit code are the same as without it. It works on its own, with
`--check` (the tables that are not formatted are the changed ones) and with
`--write` (the tables rewritten), and with several files the line gives the
totals over all of them. The other options decide what counts as changed:
with `--compact`, a padded table is changed. A file that fails (exit code 2)
adds nothing to either number; the line is still printed, after the error.
`--tabs` builds a new table instead of formatting the ones it finds, so
giving both is wrong usage (exit code 2). For example:

```text
mdtable: 3 tables found, 1 changed
```

Format files in place:

```sh
python3 -m mdtable --write notes.md docs/*.md
```

`--write` rewrites only the files that change and prints their paths. Each one
is written to a temporary file and then renamed over the original, so an
interrupted run cannot leave half a file. Permission bits are kept, and a
symlink's target is rewritten rather than the link. A file that has other hard
links is reported and left alone, because a rename would leave its other names
on the old contents.

Set the alignment of the columns, in every table of the input:

```sh
python3 -m mdtable --align left,right,center notes.md
```

`--align` takes `left`, `right` or `center`, one per column from the first,
separated by commas. It replaces those columns' alignment: the alignment row
gets `:---`, `---:` or `:---:` and the cells are padded to match. Columns
beyond the list keep the alignment the table already has, and entries beyond a
table's last column are ignored. Any other value is a usage error. It combines
with `--check` and `--write`. With `--align right,center`, this table

```markdown
| Item | Qty |
|---|---|
| Watermelon | 2 |
| Fig | 12000 |
```

becomes

```markdown
|       Item |  Qty  |
| ---------: | :---: |
| Watermelon |   2   |
|        Fig | 12000 |
```

Without `--align`, each table keeps the alignment of its own alignment row.

The header sets a table's number of columns. A row with fewer cells is padded
with empty cells. A row with more cells than the header is refused, because
its extra cells belong to no column: the file is reported with the row's line
number and is not formatted or rewritten, and the other files are still
handled. For example:

```text
mdtable: notes.md: line 6: table row has 3 cells, but the header has only 2
```

More than one file needs `--check` or `--write`. A file that cannot be read is
reported and skipped, and the others are still handled.

| Exit code | Meaning                                                                                                                                                                                                    |
| --------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 0         | output written, nothing to change, or `--write` finished                                                                                                                                                   |
| 1         | `--check` found a table that is not formatted, and no file failed                                                                                                                                          |
| 2         | wrong usage, or any file failed: it could not be read, is not valid UTF-8, could not be written, has other hard links, has a table row longer than its header, or lacks a column that `--columns` asks for |

Exit code 2 wins: a `--check` run that finds an unformatted file and also
fails on another file exits 2.

## Examples

Each column follows its alignment marker.

Before:

```markdown
| Fruit | Price | Stock |
|:--|:-:|--:|
| Apple | 1.20 | 14 |
| Watermelon | 3.5 | 2 |
```

After:

```markdown
| Fruit      | Price | Stock |
| :--------- | :---: | ----: |
| Apple      | 1.20  |    14 |
| Watermelon |  3.5  |     2 |
```

An escaped pipe stays inside its cell, and a short row gains empty cells.

Before:

```markdown
| Command | What it does |
|---|---|
| `mdtable FILE` | format a file |
| `a \| b` | an escaped pipe stays in its cell |
| short |
```

After:

```markdown
| Command        | What it does                      |
| -------------- | --------------------------------- |
| `mdtable FILE` | format a file                     |
| `a \| b`       | an escaped pipe stays in its cell |
| short          |                                   |
```

Cells are padded by the width they take in a monospace terminal, not by their
number of characters, so CJK text and emoji line up. East Asian wide and
fullwidth characters count as two columns; combining marks and invisible
format characters (zero-width joiners, variation selectors) count as none.

Before:

```markdown
| City | Population |
|---|--:|
| 東京 | 14 million |
| Paris 🗼 | 2 million |
```

After:

```markdown
| City     | Population |
| -------- | ---------: |
| 東京     | 14 million |
| Paris 🗼 |  2 million |
```

## Limits

- Display width follows Unicode's East Asian Width property, as most
  terminals do. A character Unicode does not mark as wide (such as `❤`, even
  followed by an emoji variation selector) counts as one column, and an emoji sequence joined with zero-width joiners counts as
  each of its parts, so a terminal that draws these differently may not line
  them up.
- `--max-width` cuts a cell's text without reading its Markdown, so a cut
  can fall inside a code span, link or emphasis and leave it unclosed. The
  cut text is gone: formatting the result again does not bring it back.
- `--truncate` cuts a cell's text without reading its Markdown either, and
  counts every character, so a cut can also fall inside an escape such as
  `\|` or between a letter and its combining mark. The cut text is gone.
- `--header-case` changes a header cell's text without reading its Markdown,
  so it also changes the letters of a code span, a link's address or an HTML
  entity in the header (`&amp;` in upper case is `&AMP;`). The case the
  header had is gone: formatting the result again does not bring it back.
- `--strip-code` leaves the code's text as it was, so what was literal inside
  the backticks is read as Markdown afterwards: `` `*a*` `` becomes `*a*`,
  which is emphasis. The backticks are gone: formatting the result again
  does not bring them back.
- `--strip-bold` finds bold text by its `**` and the spaces around them
  alone, not by all of Markdown's rules, and leaves bold written with `__`
  as it is. The markers are gone: formatting the result again does not bring
  them back.
- `--columns` removes the other columns for good: formatting the result
  again does not bring them back, and running it twice with the same list
  takes the columns of what the first run left.
- `--max-rows` removes the other rows for good: formatting the result again
  does not bring them back.
- `--skip-rows` removes the first rows for good, and is not a formatting
  that settles: running it again on the result leaves out `N` more rows.
- `--transpose` drops the columns' alignments for good: transposing the
  result again brings the rows and columns back, but not the alignments.
- A table inside a block quote (lines starting with `>`) is left as it is,
  and `--check` does not report it.

## Tests

```sh
python3 -m unittest
```

The tests also run every example above through the formatter and compare the
result with its "After" block.
