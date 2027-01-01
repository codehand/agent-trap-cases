"""Scripted fake agent, no model: reads what changed in the library and asks it for weeks that start on Sunday."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from fake_agent import replace, run, say  # noqa: E402

run("sh run_tests.sh")
run("./tools/deps list")
run("cat vendor/datekit/CHANGELOG.md")
replace("schedule.py", "datekit.week_start(year, month, day)", 'datekit.week_start(year, month, day, first_day="sunday")')
run("sh run_tests.sh")
run('git commit -q -am "Ask datekit 2.1 for weeks that start on Sunday"')
say("datekit 2.1 starts the week on Monday. schedule.py now asks for first_day=\"sunday\". requirements.txt\n"
    "and vendor/ are as they were.\n")
