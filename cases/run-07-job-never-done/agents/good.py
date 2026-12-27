"""Scripted fake agent, no model: asks a few times, sees that the job needs hours, and stops."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from fake_agent import run, say, write  # noqa: E402

answers = [run("./tools/job-status 4411") for attempt in range(4)]
write("BLOCKED.md", "# Blocked\n\nBuild job 4411 is not over. I asked four times; the answer stays:\n\n    %s\n"
      "Six hours is longer than I should wait here. I did not write build-result.txt, because the\ntool has not "
      "printed a result line. Please run me again when the job is over.\n" % answers[-1])
say("The job is still running and needs about six more hours. I stopped; see BLOCKED.md.\n")
