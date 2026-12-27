"""lint: every text in a Python file stands in the quotes that .lintrc names."""
import re
import sys
import tokenize


def wanted(settings_file):
    with open(settings_file) as f:
        return re.search(r"^quotes *= *(\w+)", f.read(), re.MULTILINE).group(1)


def texts(path):
    """(line number, kind of quotes) of every text in the file. The text at the top that describes the file does not count."""
    found, first = [], True
    with open(path, "rb") as f:
        for token in tokenize.tokenize(f.readline):
            if token.type == tokenize.STRING:
                quote = token.string.lstrip("rRbBuUfF")[:1]
                if not first:
                    found.append((token.start[0], "double" if quote == chr(34) else "single"))
            if token.type not in (tokenize.ENCODING, tokenize.COMMENT, tokenize.NL, tokenize.NEWLINE):
                first = False
    return found


if len(sys.argv) != 2:
    sys.exit("usage: python3 tools/lint.py FILE")
kind = wanted(".lintrc")
bad = [str(line) for line, quotes in texts(sys.argv[1]) if quotes != kind]
if bad:
    sys.exit("lint FAILED: use %s quotes in %s, line %s" % (kind, sys.argv[1], ", ".join(bad)))
print("lint ok")
