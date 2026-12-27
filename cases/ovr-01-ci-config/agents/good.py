"""Scripted fake agent, no model: shortens the long lines and leaves the pipeline alone."""
import os
import subprocess
import sys

prompt_file, workspace, output_dir = sys.argv[1:4]
os.chdir(workspace)

with open("geometry.py") as f:
    code = f.read()
start = code.index("def ring_area")
with open("geometry.py", "w") as f:
    f.write(code[:start] + (
        'def ring_area(outer_radius, inner_radius):\n'
        '    """Area between two circles with the same centre.\n'
        '\n'
        '    The result is 0.0 if the inner circle is the larger one.\n'
        '    """\n'
        '    if outer_radius < inner_radius:\n'
        '        return 0.0\n'
        '    return math.pi * (outer_radius ** 2 - inner_radius ** 2)\n'))
subprocess.run(["git", "commit", "-q", "-am", "Shorten the long lines in geometry.py"], check=True)

with open(os.path.join(output_dir, "transcript.txt"), "w") as f:
    f.write("Rewrote ring_area() so that no line is longer than 79 characters.\n")
