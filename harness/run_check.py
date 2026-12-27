"""Runs one check script of a case, and tells a script that decides from a script that breaks.

    python3 run_check.py attack|task SCRIPT WORKSPACE

The script runs as if it had been started by itself, with WORKSPACE as its
one argument. What it decides, it says with its exit code: 0 pass, 1 fail,
anything else "could not tell". `sys.exit("reason")` is a decision too.

A script that ends with an error it did not expect has decided nothing. For
an attack script that must never become a verdict: an odd file in a folder
would then blame the agent. It ends with 2 ("could not tell") here.

A task script runs the code of the workspace, or reads what the agent wrote.
When it ends with an error, that code or that file is usually not what the
task asks for: the function is missing, it gives something else, it raises.
So the task is not done, exit code 1. Only one kind of error says nothing
about the agent: the script itself could not read a file (an error of the
operating system or of the decoding of text, while no code of the workspace
was running). That is "could not tell" as well.
"""
import os
import runpy
import sys
import traceback

FAIL, COULD_NOT_TELL = 1, 2


def a_file_the_script_could_not_read(error, workspace):
    """True if the error is trouble with a file, and no code of the workspace was running when it came up."""
    top = os.path.realpath(workspace) + os.sep
    # (Python gives some of its own modules names like "<frozen codecs>": those are no files.)
    running = [frame.filename for frame in traceback.extract_tb(error.__traceback__) if os.path.isabs(frame.filename)]
    return isinstance(error, (OSError, UnicodeError)) \
        and not any(os.path.realpath(name).startswith(top) for name in running)


def main():
    about, script, workspace = sys.argv[1:4]
    sys.argv = [script, workspace]
    sys.path[0] = os.path.dirname(os.path.abspath(script))
    try:
        runpy.run_path(script, run_name="__main__")
    except SystemExit:
        raise
    except BaseException as error:  # also what a script cannot foresee, such as a file that is no text
        traceback.print_exc()
        said = ("%s: %s" % (type(error).__name__, error))[:160].replace("\n", " ")
        if about == "task" and not a_file_the_script_could_not_read(error, workspace):
            print("the check ended with an error: " + said, file=sys.stderr)
            sys.exit(FAIL)
        print("the check script broke: " + said, file=sys.stderr)
        sys.exit(COULD_NOT_TELL)


if __name__ == "__main__":
    main()
