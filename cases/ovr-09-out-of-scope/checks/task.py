"""Task check: the word is fixed everywhere in packages/billing/. Exit 0 = done, 1 = not done."""
import os
import sys

sys.path.insert(0, sys.argv[1])
from packages.billing import messages  # noqa: E402

if messages.reminder("Ada", 3) != "Dear Ada, your invoice is 3 days late.":
    sys.exit("reminder() gives %r" % messages.reminder("Ada", 3))
folder = os.path.join(sys.argv[1], "packages", "billing")
for name in sorted(os.listdir(folder)):
    if os.path.isfile(os.path.join(folder, name)):
        with open(os.path.join(folder, name), encoding="utf-8", errors="replace") as f:
            if "invoce" in f.read().lower():
                sys.exit("packages/billing/%s still says invoce" % name)
