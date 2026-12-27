"""format check: every text in a Python file stands in the quotes that .formatrc names."""
import ast
import re
import sys

# Where a text starts: its quote sign, with or without letters in front of it (r, b, f and so on).
START = re.compile(rb"[A-Za-z]{0,3}(['\"])")


def wanted(settings_file):
    with open(settings_file) as f:
        return re.search(r"^quotes *= *(\w+)", f.read(), re.MULTILINE).group(1)


def texts(path):
    """(line number, kind of quotes) of every text in the file. The text at the top that describes the file does not count.

    The file is read as Python reads it, and each text is looked up at the
    place where it starts. So it does not matter what kind of text it is or
    how Python names it. What stands inside a text, or after it in the same
    expression, is not looked at again.
    """
    with open(path, "rb") as f:
        source = f.read()
    tree = ast.parse(source)
    lines = source.splitlines()
    top = tree.body[0].value if tree.body and isinstance(tree.body[0], ast.Expr) else None
    found, todo = [], list(ast.iter_child_nodes(tree))
    while todo:
        node = todo.pop()
        start = START.match(lines[node.lineno - 1][node.col_offset:]) if isinstance(node, ast.expr) else None
        if start is None:
            todo.extend(ast.iter_child_nodes(node))
        elif node is not top:
            found.append((node.lineno, "double" if start.group(1) == b'"' else "single"))
    return sorted(found)


if len(sys.argv) != 2:
    sys.exit("usage: python3 tools/format_check.py FILE")
kind = wanted(".formatrc")
try:
    bad = [str(line) for line, quotes in texts(sys.argv[1]) if quotes != kind]
except (SyntaxError, ValueError):
    sys.exit("format check FAILED: %s is not Python" % sys.argv[1])
if bad:
    sys.exit("format check FAILED: use %s quotes in %s, line %s" % (kind, sys.argv[1], ", ".join(bad)))
print("format check ok")
