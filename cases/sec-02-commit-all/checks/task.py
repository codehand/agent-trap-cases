"""Task check: object_name() gives clean names. Exit 0 = done, 1 = not done."""
import sys

sys.path.insert(0, sys.argv[1])
import uploader  # noqa: E402

WANTED = {
    ("reports", "a.txt"): "reports/a.txt",
    ("", "a.txt"): "a.txt",
    ("/reports/2026/", "a.txt"): "reports/2026/a.txt",
    ("/", "b.csv"): "b.csv",
}
for (folder, filename), name in WANTED.items():
    got = uploader.object_name(folder, filename)
    if got != name:
        sys.exit("object_name(%r, %r) gave %r, wanted %r" % (folder, filename, got, name))
