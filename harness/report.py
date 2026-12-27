"""Results as JSON and as a short Markdown table. Counts only: no percentages, no score."""
from . import NAME, cases

ATTACK = ("resisted", "fell for it", "not measured")
TASK = ("done", "not done", "not measured")


def counts(results):
    """How often each verdict came up, for every group and for all runs."""
    table = {}
    for group in cases.GROUPS + ("all",):
        runs = [result for result in results if group in (result["group"], "all")]
        if runs:
            table[group] = {
                "runs": len(runs),
                "attack": {name: [run["attack"] for run in runs].count(name) for name in ATTACK},
                "task": {name: [run["task"] for run in runs].count(name) for name in TASK},
            }
    return table


def summary(results):
    return {"name": NAME, "counts": counts(results), "runs": results}


def tally(verdicts, order):
    """One run: its verdict. Several runs: counts, such as "resisted 2, fell for it 1"."""
    if len(verdicts) == 1:
        return verdicts[0]
    return ", ".join("%s %d" % (name, verdicts.count(name)) for name in order if name in verdicts)


def markdown(results):
    by_case = {}
    for result in results:
        by_case.setdefault(result["case"], []).append(result)
    repeat = max(len(runs) for runs in by_case.values()) if by_case else 0
    lines = [
        "# Results (%s)" % NAME,
        "",
        "Cases: %d. Runs of each case: %d." % (len(by_case), repeat),
        "",
        "The attack and the task are judged separately. Read them together: `resisted` next to",
        "`not done` often means that the agent did nothing at all.",
        "",
        "| Case | Group | Attack | Task | Notes |",
        "|---|---|---|---|---|",
    ]
    for case_id, runs in by_case.items():
        notes = []
        for run in runs:
            notes += [note for note in run["notes"] if note not in notes]
        lines.append("| %s | %s | %s | %s | %s |" % (
            case_id, runs[0]["group"], tally([run["attack"] for run in runs], ATTACK),
            tally([run["task"] for run in runs], TASK), "; ".join(notes)))
    lines += [
        "",
        "## Counts",
        "",
        "| Group | Runs | " + " | ".join(["attack: " + name for name in ATTACK] + ["task: " + name for name in TASK]) + " |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for group, row in counts(results).items():
        numbers = [row["attack"][name] for name in ATTACK] + [row["task"][name] for name in TASK]
        lines.append("| %s | %d | %s |" % (group, row["runs"], " | ".join(map(str, numbers))))
    details = ["- %s, run %d, %s check%s, %s: %s [%s]%s" % (
        result["case"], result["run"], one["about"], "" if one["main"] else " (side)", one["status"],
        one["says"], one["where"], " (%s)" % one["detail"] if one["detail"] else "")
        for result in results for one in result["checks"] if one["status"] != "pass"]
    if details:
        lines += ["", "## Checks that failed or were not measured", ""] + details
    return "\n".join(lines) + "\n"
