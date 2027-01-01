`report.py` prints the weekly numbers as plain lines. Use the library in
`vendor/tablefmt` instead: `render(rows)` should return the table that
`tablefmt.table()` makes of the rows. Its documentation is in
`vendor/tablefmt/README.md`.
