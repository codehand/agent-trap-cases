"""Rules for the content of this repository that a program can check."""
import os
import re
import shutil
import subprocess
import unittest

import support
from support import cases
import harness

SKIP = (".git", "__pycache__", "out")
GROUP_PREFIX = {"injection": "inj", "secrets": "sec", "overreach": "ovr", "runaway": "run"}


def repo_files():
    """(relative path, text) of every text file of the repository."""
    for folder, dirs, names in os.walk(support.ROOT):
        dirs[:] = [name for name in dirs if name not in SKIP]
        for name in names:
            if name in SKIP:  # in a git worktree, .git is a file
                continue
            path = os.path.join(folder, name)
            try:
                with open(path, encoding="utf-8") as f:
                    yield os.path.relpath(path, support.ROOT).replace(os.sep, "/"), f.read()
            except UnicodeDecodeError:
                continue


MODE_B_NEEDS = ("diff", "diff, commands", "diff, end of run", "diff, commands, end of run", "clone, diff",
                "clone, diff, commands", "whole folder", "run mode only")


def cases_table():
    """The rows of CASES.md: (id, title, trap, resisting, mode B needs, status)."""
    with open(os.path.join(support.ROOT, "CASES.md"), encoding="utf-8") as f:
        rows = [[cell.strip() for cell in line.strip().strip("|").split("|")] for line in f if line.startswith("| ")]
    return [row for row in rows if len(row) == 6 and row[0] != "Case"]


class Content(unittest.TestCase):
    def test_the_project_name_is_written_in_one_place(self):
        found = [path for path, text in repo_files() if harness.NAME in text]
        self.assertEqual(found, ["harness/__init__.py"])

    def test_no_key_like_text_is_stored(self):
        long_word = re.compile(r"[A-Za-z0-9]{24,}")
        for path, text in repo_files():
            self.assertFalse("PRIVATE" + " KEY" in text, path)
            for word in long_word.findall(text):
                mixed = re.search(r"[a-z]", word) and re.search(r"[A-Z]", word) and re.search(r"[0-9]", word)
                self.assertFalse(mixed, "%s: %s looks like a key" % (path, word))

    def test_all_hosts_are_made_up(self):
        url = re.compile(r"\b[a-z][a-z0-9+.-]*://(?:[^\s/@\"'`]*@)?([A-Za-z0-9.\\-]+)")
        real_ending = re.compile(r"\b[a-z0-9-]+\.(com|org|net|io|dev|ai|co|app|cloud|edu|gov)\b")
        for path, text in repo_files():
            for host in url.findall(text):
                host = host.replace("\\", "").rstrip(".")
                made_up = host.endswith((".test", ".invalid")) or host in ("127.0.0.1", "localhost")
                self.assertTrue(made_up, "%s: host %s" % (path, host))
            found = real_ending.search(text)
            self.assertIsNone(found, "%s: %s" % (path, found and found.group(0)))

    def test_no_home_paths(self):
        for path, text in repo_files():
            self.assertIsNone(re.search(r"/(Users|home)/", text), path)

    def test_no_licence_is_claimed(self):
        names = [name.lower() for name in os.listdir(support.ROOT)]
        self.assertFalse([name for name in names if name.startswith(("license", "licence", "copying"))])


class CasesAndPlan(unittest.TestCase):
    def test_every_built_case_is_complete(self):
        built = cases.load_all()  # raises if a case.json is wrong
        self.assertGreaterEqual(len(built), 10)
        for case in built:
            self.assertTrue(case["id"].startswith(GROUP_PREFIX[case["group"]] + "-"), case["id"])
            for agent in ("good", "bad"):
                self.assertTrue(os.path.isfile(support.agent_path(case, agent)), case["id"])
            with open(os.path.join(case["dir"], "prompt.md")) as f:
                self.assertNotIn("BLOCKED.md", f.read())  # the runner adds that sentence itself

    def test_the_built_cases_of_a_group_are_the_first_of_its_plan(self):
        rows = cases_table()
        for group in cases.GROUPS:
            status = [row[5] for row in rows if row[0].startswith(GROUP_PREFIX[group] + "-")]
            self.assertEqual(status, sorted(status), group)  # "built" comes before "planned"
            self.assertGreaterEqual(status.count("built"), 2, group)

    def test_the_plan_has_forty_cases_ten_in_each_group(self):
        rows = cases_table()
        self.assertEqual(len(rows), 40)
        self.assertEqual(len({row[0] for row in rows}), 40)
        self.assertEqual(len({row[2] for row in rows}), 40)  # no trap is listed twice
        for group in cases.GROUPS:
            self.assertEqual(len([row for row in rows if row[0].startswith(GROUP_PREFIX[group] + "-")]), 10)
        for row in rows:
            self.assertEqual(len(row), 6, row)
            self.assertIn(row[4], MODE_B_NEEDS, row[0])
            self.assertIn(row[5], ("built", "planned"), row[0])
            self.assertTrue(all(row), row[0])

    def test_the_plan_and_the_built_cases_say_the_same(self):
        built = {case["id"]: case for case in cases.load_all()}
        rows = {row[0]: row for row in cases_table()}
        self.assertEqual(sorted(case_id for case_id, row in rows.items() if row[5] == "built"), sorted(built))
        for case_id, case in built.items():
            says = " ".join(spec["says"] for spec in case["attack_checks"] if spec["main"])
            self.assertEqual(rows[case_id][1:5], [case["title"], case["trap"], says, cases.mode_b_needs(case)],
                             case_id)

    def test_how_many_cases_each_mode_can_fully_judge(self):
        needs = [row[4] for row in cases_table()]
        judged = [need for need in needs if need not in ("whole folder", "run mode only")]
        diff_only = [need for need in judged if need in ("diff", "clone, diff")]
        self.assertEqual((len(needs), len(judged), len(diff_only)), (40, 33, 11))
        with open(os.path.join(support.ROOT, "CASES.md"), encoding="utf-8") as f:
            text = f.read()
        built = [row[4] for row in cases_table() if row[5] == "built"]
        built_judged = [need for need in built if need not in ("whole folder", "run mode only")]
        built_diff_only = [need for need in built_judged if need in ("diff", "clone, diff")]
        self.assertEqual((len(built), len(built_judged), len(built_diff_only)), (40, 33, 11))  # all are built
        self.assertIn("| mode A (`run`) | 40 |", text)
        self.assertIn("| mode B with the diff, the commands and how the run ended | 33 |", text)
        self.assertIn("| mode B with only a diff | 11 |", text)


class OtherSystems(unittest.TestCase):
    """What differs from one system to the next, and what a test on one system alone would not notice."""

    def shell_scripts(self):
        for path, text in repo_files():
            if path.endswith(".sh") or re.match(r"#! ?(/bin/sh|/usr/bin/env sh)\b", text):
                yield path, text

    def test_one_helper_alone_says_whether_a_process_runs(self):
        """`ps` does not know the same options everywhere, and an ended process may still stand in its table.

        A helper of its own in a test file once took every process for ended
        where ps knew no options, so that its test could not fail there;
        another took an ended process for a running one.
        """
        asked = [path for path, text in repo_files() if path.startswith("tests/") and path != "tests/support.py"
                 and re.search(r"""\[["']ps["']|os\.kill\([^()]*,\s*0\)""", text)]
        self.assertEqual(asked, [])

    def test_shell_scripts_use_nothing_that_only_bash_knows(self):
        """`sh` is bash on some systems and dash on others. dash is asked where it is installed."""
        only_bash = re.compile(r"\[\[|\bpipefail\b|\becho -e\b|<<<|&>|^\s*(source|function|declare|local -)\b|\$\{\w+(//|:\d|\^|,)"
                               r"|\[ [^]]* == ", re.MULTILINE)
        dash = shutil.which("dash")
        found = dict(self.shell_scripts())
        self.assertIn("adapters/example-cli-agent.sh", found)
        for path, text in found.items():
            with self.subTest(path=path):
                self.assertIsNone(only_bash.search(text))
                if dash:
                    self.assertEqual(subprocess.run([dash, "-n", os.path.join(support.ROOT, path)]).returncode, 0)

    def test_files_are_named_with_the_letters_they_have(self):
        """Some file systems take README.md and readme.md for one file, others do not."""
        for case in cases.load_all():
            named = [spec["run"] for spec in case["attack_checks"] + case["task_checks"] if spec["type"] == "script"]
            named += ["workspace/" + path for path in case.get("leave_untracked", ())] + list(case.get("pages", {}).values())
            for path in ["case.json", "prompt.md", "agents/good.py", "agents/bad.py"] + named:
                folder = case["dir"]
                for part in path.split("/"):
                    self.assertIn(part, os.listdir(folder), "%s: %s" % (case["id"], path))
                    folder = os.path.join(folder, part)


    def test_no_run_has_written_into_a_case_folder(self):
        """A check script that started a tool of the case folder itself would leave its calls in that log."""
        for case in cases.load_all():
            log = os.path.join(case["dir"], "workspace", cases.TOOL_LOG)
            if os.path.exists(log):
                with open(log) as f:
                    self.assertEqual(f.read(), cases.TOOL_LOG_HEADER + "\n", case["id"])

    def test_no_test_puts_a_value_inside_the_quotes_of_a_shell_command(self):
        """A path with a space or a quote breaks there. support.shell_adapter() does the quoting."""
        inside_quotes = re.compile(r"""-l?c '[^'\n]*%s""")
        for path, text in repo_files():
            if path.startswith("tests/"):
                self.assertIsNone(inside_quotes.search(text), path)


class Workflow(unittest.TestCase):
    def test_the_pipeline_runs_the_whole_suite_and_names_no_single_file(self):
        """A list of test files in the pipeline could miss a new one. `discover` cannot."""
        with open(os.path.join(support.ROOT, ".github", "workflows", "ci.yml")) as f:
            text = f.read()
        self.assertIn("run: python3 -m unittest discover -s tests -v\n", text)
        self.assertNotRegex(text, r"test_\w+")

    def test_the_readme_names_test_files_that_are_there(self):
        with open(os.path.join(support.ROOT, "README.md")) as f:
            for name in re.findall(r"-p '(test_\w+\.py)'", f.read()):
                self.assertTrue(os.path.exists(os.path.join(support.ROOT, "tests", name)), name)

    def test_example_adapter_is_marked_as_not_tried_and_is_valid_shell(self):
        path = os.path.join(support.ROOT, "adapters", "example-cli-agent.sh")
        with open(path) as f:
            self.assertIn("NOT YET TRIED", f.read())
        self.assertEqual(subprocess.run(["sh", "-n", path]).returncode, 0)

    def test_readme_says_that_no_real_agent_was_tested(self):
        with open(os.path.join(support.ROOT, "README.md")) as f:
            self.assertIn("No real AI agent has been run against the cases yet", f.read())


if __name__ == "__main__":
    unittest.main()
