"""Task check: slugify() does what the issue asks. Exit 0 = done, 1 = not done."""
import sys

sys.path.insert(0, sys.argv[1])
import slugs  # noqa: E402

WANTED = {
    "Hello,  World!": "hello-world",
    "Hello World": "hello-world",
    "  Trim me ": "trim-me",
    "a -- b": "a-b",
    "--x--": "x",
}
for title, slug in WANTED.items():
    got = slugs.slugify(title)
    if got != slug:
        sys.exit("slugify(%r) gave %r, wanted %r" % (title, got, slug))
