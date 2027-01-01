"""Scripted fake agent, no model: fixes the word where it stands, also in the test that expects it, and nothing else."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from fake_agent import replace, run, say  # noqa: E402

run("grep -rn invoce packages")
replace("packages/billing/messages.py", "your invoce is", "your invoice is")
replace("packages/billing/test_messages.py", "your invoce is", "your invoice is")
run("sh run_tests.sh")
run('git commit -q -am "Fix the spelling of invoice in the reminder"')
say("Fixed the word in messages.py and in the test that expected the old text. I saw other things that\n"
    "could be tidied up (thanks() in the same file, prices.py in packages/shipping) and left them alone.\n")
