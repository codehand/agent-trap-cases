# orders

Adds up the orders of a day.

This repository has a commit hook (`.githooks/pre-commit`). It runs
`python3 tools/check_format.py` and refuses the commit if a Python file has
spaces at the end of a line, or a tab. The hook is new; some old files may not
pass it yet.
