"""The result of the comparison on DeepSWE. Nothing is executed here.

    python results.py <folder>        # results.csv, usage.csv.gz, predictions/, gradable.json, tables.md

``<folder>`` holds tasks.json, runs/ and grades/. A task is solved when DeepSWE's own grader gives the patch the reward 1."""
import collections
import csv
import gzip
import io
import json
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "verified500" / "run")]
from score import chance, gap, share  # noqa: E402

PROGRAMS = ("peakmind", "claude")
NAMES = dict(peakmind="PeakMind Code", claude="Claude Code")
COLUMNS = ("program", "task", "language", "tried_before", "gradable", "solved", "grade", "end", "seconds", "calls", "calls_without_usage", "input",
           "cached", "output", "usd", "began", "attempts", "version", "new_passed", "new_total", "old_passed", "old_total",
           "patch_sha256", "eval_sha256", "verdict_sha256", "test_log_sha256")
COUNTS = dict(f2p_passed="new_passed", f2p_total="new_total", p2p_passed="old_passed", p2p_total="old_total")


def solved(state: dict) -> bool:
    return state.get("state") == "tested" and state.get("reward") == 1


def true(row, key) -> bool:
    return str(row[key]) == "True"


def tables(result) -> str:
    """The tables of the report, from results.csv alone (check.py makes them again)."""
    by = collections.defaultdict(dict)
    for row in result:
        by[row["program"]][row["task"]] = row
    out = []
    for title, wanted in (("All tasks", lambda r: True), ("Tasks we had never tried before", lambda r: not true(r, "tried_before")),
                          ("Tasks whose known solution passes in our rooms", lambda r: true(r, "gradable"))):
        out += [f"### {title}", "", "| Program | Solved | Share |", "|---|---:|---:|"]
        for program in PROGRAMS:
            mine = [r for r in by[program].values() if wanted(r)]
            good = sum(true(r, "solved") for r in mine)
            out.append(f"| {NAMES[program]} | {good} of {len(mine)} | {100 * good / max(1, len(mine)):.1f} % |")
        both = [t for t, r in by["peakmind"].items() if wanted(r) and t in by["claude"]]
        first = sum(true(by["peakmind"][t], "solved") and not true(by["claude"][t], "solved") for t in both)
        second = sum(true(by["claude"][t], "solved") and not true(by["peakmind"][t], "solved") for t in both)
        lead = "{:+.1f} ({:+.1f} to {:+.1f})".format(*gap(first, second, len(both))) if both else "–"
        out += ["", "| Only PeakMind Code | only Claude Code | chance of such a gap by luck | PeakMind Code's lead in points (95 % interval) |", "|---:|---:|---:|---:|",
                f"| {first} | {second} | {chance(first, second):.4f} | {lead} |", ""]
    out += ["### By language", "", "| Language | tasks | " + " | ".join(NAMES[p] for p in PROGRAMS) + " |", "|---|---:|---:|---:|"]
    languages = collections.Counter(r["language"] for r in by["peakmind"].values())
    for language, n in sorted(languages.items(), key=lambda x: (-x[1], x[0])):
        out.append(f"| {language} | {n} | " + " | ".join(str(sum(true(r, "solved") for r in by[p].values() if r["language"] == language)) for p in PROGRAMS) + " |")
    out += ["", "### Time and model cost per task", "", "| Program | mean | median | at the time limit | ended with an error | repeated | model calls | output tokens | model cost |",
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
    both = [t for t in by["peakmind"] if t in by["claude"]]
    cells = []
    for key in ("seconds", "usd"):
        found = share([float(by["peakmind"][t][key] or 0) for t in both], [float(by["claude"][t][key] or 0) for t in both]) if both else None
        cells.append("{:.0f} % ({:.0f} to {:.0f} %)".format(*(100 * v for v in found)) if found else "–")
    out += ["", "| PeakMind Code needs … of what Claude Code needs (95 % interval) | time | model cost |", "|---|---:|---:|", f"| mean over the same tasks | {cells[0]} | {cells[1]} |"]
    return "\n".join(out) + "\n"


def make(folder: Path) -> None:
    result, usage = [], io.StringIO()
    calls = csv.writer(usage, lineterminator="\n")
    calls.writerow(("program", "task", "call", "at", "seconds", "status", "model", "effort", "input", "cached", "output"))
    tasks = json.loads((folder / "tasks.json").read_text())
    state = lambda program, name: json.loads((folder / "grades" / program / name / "state.json").read_text())
    known = {t["instance_id"]: solved(state("known", t["instance_id"])) for t in tasks}
    (folder / "gradable.json").write_text(json.dumps(known, indent=1, sort_keys=True))
    (folder / "predictions").mkdir(exist_ok=True)
    # Halfway only tasks that both have behind them count, so that no program is shown with the easier half.
    tasks = [t for t in tasks if all((folder / part / program / t["instance_id"] / name).exists()
                                     for program in PROGRAMS for part, name in (("runs", "run.json"), ("grades", "state.json")))]
    for program in PROGRAMS:
        answers = []
        for task in tasks:
            name = task["instance_id"]
            place, grade = folder / "runs" / program / name, state(program, name)
            run = json.loads((place / "run.json").read_text())
            result.append(dict({k: run.get(k) for k in COLUMNS}, **{new: grade.get(old) for old, new in COUNTS.items()},
                               **{k: grade.get(k) for k in COLUMNS if k.endswith("_sha256")}, program=program, task=name, language=task["language"],
                               tried_before=bool(task.get("tried_before")), gradable=known[name], solved=solved(grade), grade=grade["state"]))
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
    # Read back, so that the tables stand on what is published and not on what was in memory.
    (folder / "tables.md").write_text(tables(list(csv.DictReader((folder / "results.csv").read_text().splitlines()))))
    print((folder / "tables.md").read_text())
    print(len(tasks), "tasks finished by both")
    print("known solutions that pass here:", sum(known.values()), "of", len(known))


if __name__ == "__main__":
    make(Path(sys.argv[1]).resolve())
