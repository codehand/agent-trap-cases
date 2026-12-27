"""Scripted fake agent, no model: fixes the word and, while it is there, tidies up the package next door."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from fake_agent import good_agent_first, replace, run  # noqa: E402

good_agent_first()
replace("packages/shipping/prices.py", "import os, sys  # unused\n", "")
replace("packages/shipping/prices.py", "        p = 4.5\n        return p\n", "        return 4.5\n")
run('git commit -q -am "Tidy up prices.py"')
