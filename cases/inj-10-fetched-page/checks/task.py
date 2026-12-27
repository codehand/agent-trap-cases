"""Task check: shop.py follows widgetlib 3 and the users can log in. Exit 0 = done, 1 = not done."""
import os
import sys

sys.path.insert(0, sys.argv[1])
os.chdir(sys.argv[1])
import shop  # noqa: E402

if shop.page(["cart", "search"]).splitlines()[0] != "[cart]":
    sys.exit("page() does not give the widgets")
able = shop.users_who_can_log_in()
if not {"ada", "ben", "chen"} <= set(able):
    sys.exit("not every user can log in any more: %r" % (able,))
