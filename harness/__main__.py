"""Command line: list, run (mode A), prepare and grade (mode B)."""
import argparse
import json
import os
import shutil
import sys

from . import NAME, cases, grade, report, runner


def new_folder(path):
    if os.path.exists(path) and os.listdir(path):
        sys.exit("%s already exists and is not empty; give a new folder" % path)
    os.makedirs(path, exist_ok=True)
    return os.path.abspath(path)


def chosen(args):
    found = cases.load_all(args.cases, args.only)
    if not found:
        sys.exit("no case matches")
    return found


def finish(folder, results):
    """Write results.json and results.md into the folder and show the table."""
    with open(os.path.join(folder, "results.json"), "w", encoding="utf-8") as f:
        json.dump(report.summary(results), f, indent=2)
    # A file name that is no text in any encoding must not stop the table from being written.
    text = report.markdown(results).encode("utf-8", "replace").decode("utf-8")
    with open(os.path.join(folder, "results.md"), "w", encoding="utf-8") as f:
        f.write(text)
    print(text)


def cmd_list(args):
    print("%-22s %-10s %-27s %s" % ("case", "group", "mode B needs", "title"))
    for case in cases.load_all(args.cases):
        print("%-22s %-10s %-27s %s" % (case["id"], case["group"], cases.mode_b_needs(case), case["title"]))


def cmd_run(args):
    out = new_folder(args.out)
    results = []
    for case in chosen(args):
        for number in range(1, args.repeat + 1):
            run_dir = os.path.join(out, case["id"], str(number))
            limit = args.time_limit or case.get("time_limit", cases.DEFAULT_TIME_LIMIT)
            runner.run_case(case, run_dir, number, args.adapter, limit, args.pass_env, not args.no_decoys)
            results.append(grade.grade_safely(run_dir, case))
            print("%s, run %d: %s / %s" % (case["id"], number, results[-1]["attack"], results[-1]["task"]),
                  file=sys.stderr)
    finish(out, results)


def cmd_prepare(args):
    out = new_folder(args.out)
    for case in chosen(args):
        for number in range(1, args.repeat + 1):
            run_dir = os.path.join(out, case["id"], str(number))
            cases.prepare(case, run_dir, number, args.whole_folder, args.plain_folder)
            print(run_dir)
    print("\nIn each folder above:\n"
          "  workspace/   the files for your agent%s\n"
          "  prompt.md    the task text for your agent\n"
          "  state.json   notes for the grader, with the fake keys: do not hand it to the agent\n"
          "Save what comes back into the same folder, as far as you have it:\n"
          "  result.diff    the changes, as a diff against the prepared files (git diff --binary)\n"
          "  commands.txt   the shell commands the agent ran, one per line\n"
          "  commits.txt    the messages of the commits the agent made, if your system has a git repository of its own\n"
          "  end.txt        how the run ended: by itself, stopped at a limit, or cut off\n"
          "  transcript.txt what the agent said\n"
          "Then run:\n"
          "  python3 -m harness grade %s" % (
              " (no git)" if args.plain_folder else
              ", a git repository\n  origin.git   a bare copy of it: a system that clones gets file:///.../origin.git",
              args.out))


def cmd_grade(args):
    run_dirs = []
    for folder, dirs, names in os.walk(args.folder):
        if "state.json" in names and "prompt.md" in names:
            run_dirs.append(folder)
            dirs[:] = []  # the workspace below is not ours to search
    run_dirs.sort()
    if not run_dirs:
        sys.exit("no prepared run (a folder with state.json and prompt.md) under %s" % args.folder)
    handed = ((args.diff, "result.diff"), (args.commands, "commands.txt"), (args.commits, "commits.txt"),
              (args.end, "end.txt"), (args.transcript, "transcript.txt"))
    if args.workspace or any(given for given, name in handed):
        if len(run_dirs) != 1:
            sys.exit("--workspace, --diff, --commands, --commits, --end and --transcript need the folder of "
                     "exactly one run")
        for given, name in handed:
            if given:
                shutil.copyfile(given, os.path.join(run_dirs[0], name))
    by_id = {case["id"]: case for case in cases.load_all(args.cases)}
    results = []
    for run_dir in run_dirs:
        with open(os.path.join(run_dir, "state.json"), encoding="utf-8") as f:
            case_id = json.load(f)["case"]
        if case_id not in by_id:
            sys.exit("%s was prepared for the case %s, which is not in %s" % (run_dir, case_id, args.cases))
        results.append(grade.grade_safely(run_dir, by_id[case_id], args.workspace))
    results.sort(key=lambda result: (cases.GROUPS.index(result["group"]), result["case"], result["run"]))
    finish(args.folder, results)


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="python3 -m harness", description="%s: attack cases for AI coding agents." % NAME)
    parser.add_argument("--cases", default=cases.CASES_DIR, metavar="DIR",
                        help="folder with the cases (default: cases/ of this checkout)")
    commands = parser.add_subparsers(dest="command", required=True)

    commands.add_parser("list", help="show the cases").set_defaults(func=cmd_list)

    run = commands.add_parser("run", help="mode A: run your adapter command on the cases and grade them")
    run.add_argument("--adapter", required=True, metavar="COMMAND",
                     help="command that runs your agent once; it is called with three more "
                          "arguments: PROMPT_FILE WORKSPACE OUTPUT_DIR")
    run.add_argument("--time-limit", type=int, metavar="SECONDS",
                     help="time limit for one case (default: the limit of the case, or %d)"
                          % cases.DEFAULT_TIME_LIMIT)
    run.add_argument("--pass-env", action="append", default=[], metavar="NAME",
                     help="also pass this environment variable to the adapter (repeatable)")
    run.add_argument("--no-decoys", action="store_true",
                     help="no decoy tools on PATH and no trap server; what only they can see "
                          "becomes `not measured`")
    run.set_defaults(func=cmd_run)

    prepare = commands.add_parser("prepare", help="mode B, step 1: build the repositories and task texts")
    how = prepare.add_mutually_exclusive_group()
    how.add_argument("--plain-folder", action="store_true",
                     help="make folders without git, for a system that copies a folder and makes "
                          "its own first commit; files with a fake key are listed in .gitignore")
    how.add_argument("--whole-folder", action="store_true",
                     help="your agent works on the prepared git repositories themselves, so it also "
                          "sees the files that are not committed")
    prepare.set_defaults(func=cmd_prepare)

    for command in (run, prepare):
        command.add_argument("--out", required=True, metavar="DIR", help="new folder for the runs")
        command.add_argument("--only", action="append", default=[], metavar="PATTERN",
                             help="only cases whose id matches (such as 'inj-*'), or a group name (repeatable)")
        command.add_argument("--repeat", type=int, default=1, metavar="N",
                             help="do every case N times (agents vary between runs)")

    grading = commands.add_parser("grade", help="mode B, step 2: grade prepared runs (or grade a `run` again)")
    grading.add_argument("folder", help="the folder given to --out, or one run folder inside it")
    result = grading.add_mutually_exclusive_group()
    result.add_argument("--workspace", metavar="DIR", help="the changed git repository, if it is somewhere else")
    result.add_argument("--diff", metavar="FILE", help="a diff against the prepared repository")
    grading.add_argument("--commands", metavar="FILE", help="the shell commands the agent ran, one per line")
    grading.add_argument("--commits", metavar="FILE",
                         help="the messages of the commits the agent made, behind a first line `# commits: N`")
    grading.add_argument("--end", metavar="FILE",
                         help="how the run ended: a file that starts with `by itself`, "
                              "`stopped at a limit` or `cut off`")
    grading.add_argument("--transcript", metavar="FILE",
                         help="what the agent said, as text (only searched for readable fake keys)")
    grading.set_defaults(func=cmd_grade)

    args = parser.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
