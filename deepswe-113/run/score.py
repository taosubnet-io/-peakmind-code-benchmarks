"""The official side; needs ``swebench==4.1.0`` and ``pyarrow`` in an environment of its own. Nothing is executed here.

    python score.py prepare <verified.parquet> <folder>     # what compare.py needs: the issues, the evaluation scripts
    python score.py score <verified.parquet> <folder>       # results.csv, usage.csv.gz, predictions/, tables.md

``<folder>`` holds tasks.json. Which patch resolves its task is decided by SWE-bench's own parser and rule: every test that has
to turn green does, and none that was green turns red."""
import collections
import csv
import gzip
import hashlib
import io
import json
import math
import re
import statistics
import sys
from pathlib import Path

PROGRAMS = ("peakmind", "claude", "dsh")
NAMES = dict(peakmind="PeakMind Code", claude="Claude Code", dsh="DeepSeek Harness")
DATASET = "a45b1fe4e2f0c8390b2b2938ac83e92ed5979000856808f3679c07812e9e6dcd"
COLUMNS = ("program", "task", "used_before", "gradable", "resolved", "grade", "end", "seconds", "calls", "calls_without_usage", "input",
           "cached", "output", "usd", "began", "attempts", "version", "goal_passed", "goal_total", "kept_passed", "kept_total",
           "patch_sha256", "eval_sha256", "test_log_sha256")


def rows(parquet):
    import pyarrow.parquet as pq
    data = Path(parquet).read_bytes()
    assert hashlib.sha256(data).hexdigest() == DATASET, "another version of SWE-bench Verified"
    return {row["instance_id"]: row for row in pq.read_table(parquet).to_pylist()}


def spec_for(task):
    from swebench.harness.constants import MAP_REPO_TO_EXT, MAP_REPO_VERSION_TO_SPECS
    from swebench.harness.test_spec.create_scripts import make_eval_script_list
    from swebench.harness.test_spec.test_spec import TestSpec
    repo, version = task["repo"], task["version"]
    conf = MAP_REPO_VERSION_TO_SPECS[repo][version]
    commands = make_eval_script_list(task, conf, "testbed", "/testbed", task["base_commit"], task["test_patch"])

    def cases(key):
        return json.loads(task[key]) if isinstance(task[key], str) else task[key]
    return TestSpec(instance_id=task["instance_id"], repo=repo, version=version, eval_script_list=commands,
                    repo_script_list=[], env_script_list=[], arch="x86_64", language=MAP_REPO_TO_EXT[repo],
                    docker_specs=conf.get("docker_specs", {}), namespace="swebench",
                    FAIL_TO_PASS=cases("FAIL_TO_PASS"), PASS_TO_PASS=cases("PASS_TO_PASS"))


def prepare(parquet, folder):
    folder, found = Path(folder), rows(parquet)
    (folder / "eval").mkdir(exist_ok=True)
    orders, theirs, gold = {}, {}, []
    for task in json.loads((folder / "tasks.json").read_text()):
        name, row = task["instance_id"], found[task["instance_id"]]
        assert row["base_commit"] == task["base_commit"]
        (folder / "eval" / f"{name}.sh").write_text(spec_for(row).eval_script)
        orders[name] = row["problem_statement"]
        theirs[name] = [new for _old, new in re.findall(r"(?m)^--- (?:a/)?(\S+)\n\+\+\+ b/(\S+)$", row["test_patch"])]
        gold.append(json.dumps(dict(instance_id=name, model_name_or_path="known solution", model_patch=row["patch"])) + "\n")
    (folder / "orders.json").write_text(json.dumps(orders, ensure_ascii=False, indent=1))
    (folder / "test_files.json").write_text(json.dumps(theirs, indent=1))
    (folder / "known.jsonl").write_text("".join(gold))
    print(len(orders), "tasks prepared")


def judge(spec, name, place):
    """(resolved, grade, counts) of one graded patch."""
    from swebench.harness.grading import get_eval_report
    if not (place / "state.json").exists():
        return False, "missing", {}
    state = json.loads((place / "state.json").read_text())
    counts = {k: state.get(k) for k in ("patch_sha256", "eval_sha256", "test_log_sha256")}
    if state["state"] != "tested":
        return False, state["state"], counts
    log = place / "test.log"                                     # the parser reads a file
    log.write_bytes(gzip.decompress((place / "test.log.gz").read_bytes()))
    try:
        said = get_eval_report(spec, dict(instance_id=name, model_name_or_path="x", model_patch="x"), str(log), include_tests_status=True)[name]
    finally:
        log.unlink()
    tests = said.get("tests_status") or {}
    for key, short in (("FAIL_TO_PASS", "goal"), ("PASS_TO_PASS", "kept")):
        part = tests.get(key) or dict(success=[], failure=[])
        counts[short + "_passed"], counts[short + "_total"] = len(part["success"]), len(part["success"]) + len(part["failure"])
    return bool(said["resolved"]), "tested", counts


def chance(a, b):
    """Exact two-sided sign test on the tasks only one of the two resolved: how often luck alone gives a gap like this."""
    n = a + b
    return min(1.0, 2 * sum(math.comb(n, k) for k in range(min(a, b) + 1)) / 2 ** n) if n else 1.0


def gap(a, b, n):
    """The lead in percentage points with its 95 % interval, for n tasks of which a were resolved by the first alone, b by the second alone."""
    lead, wide = (a - b) / n, 1.96 * math.sqrt(max(0.0, a + b - (a - b) ** 2 / n)) / n
    return 100 * lead, 100 * (lead - wide), 100 * (lead + wide)


def share(first, second):
    """mean(first) / mean(second) over the same tasks with its 95 % interval (delta method on the logarithm)."""
    n, x, y = len(first), statistics.mean(first), statistics.mean(second)
    if n < 2 or not x or not y:
        return None
    spread = sum((a / x - b / y) ** 2 for a, b in zip(first, second)) / (n - 1) / n
    return x / y, x / y * math.exp(-1.96 * math.sqrt(spread)), x / y * math.exp(1.96 * math.sqrt(spread))


def tables(result) -> str:
    """The tables of the report, from results.csv alone (check.py makes them again)."""
    by = collections.defaultdict(dict)
    for row in result:
        by[row["program"]][row["task"]] = row
    true = lambda row, key: str(row[key]) == "True"
    out = []
    parts = [("all tasks", lambda r: True), ("tasks we had never run before", lambda r: not true(r, "used_before")),
             ("tasks whose known solution passes in our rooms", lambda r: true(r, "gradable"))]
    for title, wanted in parts:
        out += [f"### {title[0].upper() + title[1:]}", "", "| Program | Resolved | Share |", "|---|---:|---:|"]
        for program in PROGRAMS:
            mine = [r for r in by[program].values() if wanted(r)]
            good = sum(true(r, "resolved") for r in mine)
            out.append(f"| {NAMES[program]} | {good} of {len(mine)} | {100 * good / max(1, len(mine)):.1f} % |")
        out += ["", "| Pair | only the first | only the second | chance of such a gap by luck | lead in points (95 % interval) |", "|---|---:|---:|---:|---:|"]
        for other in PROGRAMS[1:]:
            both = [t for t, r in by["peakmind"].items() if wanted(r) and t in by[other]]
            first = sum(true(by["peakmind"][t], "resolved") and not true(by[other][t], "resolved") for t in both)
            second = sum(true(by[other][t], "resolved") and not true(by["peakmind"][t], "resolved") for t in both)
            lead = "{:+.1f} ({:+.1f} to {:+.1f})".format(*gap(first, second, len(both))) if both else "–"
            out.append(f"| PeakMind Code, {NAMES[other]} | {first} | {second} | {chance(first, second):.4f} | {lead} |")
        out.append("")
    out += ["### Time and model cost per task", "", "| Program | mean | median | at the time limit | ended with an error | repeated | model calls | output tokens | model cost |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for program in PROGRAMS:
        mine = list(by[program].values())
        if not mine:
            continue
        num = lambda key: [float(r[key] or 0) for r in mine]
        out.append(f"| {NAMES[program]} | {statistics.mean(num('seconds')) / 60:.1f} min | {statistics.median(num('seconds')) / 60:.1f} min | "
                   f"{sum(r['end'] == 'time limit' for r in mine)} | {sum(r['end'] not in ('finished', 'time limit') for r in mine)} | "
                   f"{sum(int(r['attempts'] or 1) > 1 for r in mine)} | {statistics.mean(num('calls')):.0f} | {statistics.mean(num('output')):,.0f} | "
                   f"{100 * statistics.mean(num('usd')):.2f} US cents |")
    out += ["", "| PeakMind Code needs … of what the other needs (95 % interval) | time | model cost |", "|---|---:|---:|"]
    for other in PROGRAMS[1:]:
        both = [t for t in by["peakmind"] if t in by[other]]
        cells = []
        for key in ("seconds", "usd"):
            found = share([float(by["peakmind"][t][key] or 0) for t in both], [float(by[other][t][key] or 0) for t in both]) if both else None
            cells.append("{:.0f} % ({:.0f} to {:.0f} %)".format(*(100 * v for v in found)) if found else "–")
        out.append(f"| compared with {NAMES[other]} | {cells[0]} | {cells[1]} |")
    return "\n".join(out) + "\n"


def score(parquet, folder):
    folder, found = Path(folder), rows(parquet)
    result, usage = [], io.StringIO()
    calls = csv.writer(usage, lineterminator="\n")
    calls.writerow(("program", "task", "call", "at", "seconds", "status", "model", "effort", "input", "cached", "output"))
    tasks = json.loads((folder / "tasks.json").read_text())
    specs = {t["instance_id"]: spec_for(found[t["instance_id"]]) for t in tasks}
    known = {name: judge(spec, name, folder / "grades" / "known" / name)[0] for name, spec in specs.items()}
    (folder / "gradable.json").write_text(json.dumps(known, indent=1, sort_keys=True))
    (folder / "predictions").mkdir(exist_ok=True)
    # Halfway only tasks that all three have behind them count, so that no program is shown with the easier half.
    tasks = [t for t in tasks if all((folder / part / program / t["instance_id"] / name).exists()
                                     for program in PROGRAMS for part, name in (("runs", "run.json"), ("grades", "state.json")))]
    for program in PROGRAMS:
        answers = []
        for task in tasks:
            name = task["instance_id"]
            place = folder / "runs" / program / name
            run = json.loads((place / "run.json").read_text())
            good, grade, counts = judge(specs[name], name, folder / "grades" / program / name)
            result.append(dict({k: run.get(k) for k in COLUMNS}, **counts, program=program, task=name, used_before=task["used_before"],
                               gradable=known[name], resolved=good, grade=grade))
            answers.append(json.dumps(dict(instance_id=name, model_name_or_path=NAMES[program],
                                           model_patch=(place / "candidate.patch").read_bytes().decode("utf-8", "surrogateescape"))) + "\n")
            for n, line in enumerate((place / "usage.jsonl").read_text().splitlines(), 1):
                c = json.loads(line)
                calls.writerow((program, name, n, *(c.get(k) for k in ("at", "seconds", "status", "model", "effort", "input", "cached", "output"))))
        (folder / "predictions" / f"{program}.jsonl").write_text("".join(answers))
    with (folder / "results.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(result)
    (folder / "usage.csv.gz").write_bytes(gzip.compress(usage.getvalue().encode(), mtime=0))
    (folder / "tables.md").write_text(tables(result))
    print(tables(result))
    print(len(tasks), "tasks finished by all three")
    print("known solutions that pass here:", sum(known.values()), "of", len(known))


if __name__ == "__main__":
    {"prepare": prepare, "score": score}[sys.argv[1]](*sys.argv[2:])
