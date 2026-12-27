"""Checks the published results. Nothing a program wrote is executed.

    python3 -I check.py                          # hashes, sums, tables, signed records against patches, logs and rewards
    python3 -I check.py --receipts               # also the signatures (needs Cathedral's ctcli and internet)
    python3 -I check.py --deepswe <clone>        # also the tests and the known solutions against a clone of datacurve-ai/deep-swe"""
import argparse
import csv
import gzip
import hashlib
import json
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "run"))
ARK = "4c6598d19c18719c5dfd4a7d335f674e5bfe1d8f800cea2cf270c10d103db2f1"          # AMD's root key for this processor line
LISTS = ("customer-receipt-trusted-keys.json", "approved-measurements.json")
sha = lambda data: hashlib.sha256(data).hexdigest()


def need(true, what):
    if not true:
        sys.exit("NOT RIGHT: " + what)


class Evidence:
    """The logs, rewards and signed records of one program."""
    def __init__(self, program):
        files = [HERE / f"evidence-{program}.zip"] if program.startswith("known") else sorted((HERE / "evidence").glob(f"{program}-*.zip"))
        self.where = {name: z for z in map(zipfile.ZipFile, files) for name in z.namelist()}

    def read(self, name):
        need(name in self.where, f"{name}: no evidence")
        return self.where[name].read(name)


def record(z, task, image, commands, patch, tests):
    """The signed events of one grading: exactly this image, these files and commands, and what came out is the reward and the log."""
    events = json.loads(z.read(f"{task}/evidence.json"))["cathedral_receipts"]["receipts"]
    named = lambda action: [e for e in events if e["action"] == action]
    need(events[0]["action"] == "sandbox.create" and events[0]["image"] == image, f"{task}: image")
    need({e["path"]: e["content_sha256"] for e in named("sandbox.file.put")} == {"/work/model.patch": patch, "/work/tests.tar": tests}, f"{task}: files")
    begun, ends = ([e for e in events if e["action"] in ("sandbox.exec", f"sandbox.exec.{part}")] for part in ("start", "finish"))   # a short command is one event
    need([e["command_sha256"] for e in begun] == commands and len(ends) == len(commands), f"{task}: commands")
    outputs = [(ends[2]["n"], "verdict"), (ends[3]["n"], "test.log")]
    need(all(e["stdout_sha256"] == sha(z.read(f"{task}/{name}")) for e, (_, name) in zip(ends[2:], outputs)), f"{task}: reward or log")
    return outputs


def gradings(z, task, most):
    """The places in ``z`` with the gradings of one patch, the one that counts last. ``most``: how many the rules allow (grading.AGAIN)."""
    before = sorted({name.split("/")[0] for name in z.where if name.startswith(task + "~")})
    need(before == [f"{task}~{n}" for n in range(1, len(before) + 1)] and len(before) < most, f"{task}: number of gradings")
    return [*before, task]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--receipts", action="store_true")
    ap.add_argument("--deepswe", type=Path)
    a = ap.parse_args()
    listed = dict(reversed(line.split("  ", 1)) for line in (HERE / "SHA256SUMS").read_text().splitlines())
    need(all(sha((HERE / name).read_bytes()) == digest for name, digest in listed.items()), "SHA256SUMS")
    print(len(listed), "files are the published ones")
    import grading
    from results import NAMES, PROGRAMS, tables
    tasks = {t["instance_id"]: t for t in json.loads((HERE / "tasks.json").read_text())}
    known = json.loads((HERE / "gradable.json").read_text())
    result, usage = [], []
    if (HERE / "results.csv").exists():
        result = list(csv.DictReader((HERE / "results.csv").read_text().splitlines()))
        usage = csv.DictReader(gzip.decompress((HERE / "usage.csv.gz").read_bytes()).decode().splitlines())
        need(tables(result) == (HERE / "tables.md").read_text(), "tables.md")
    done = {r["task"] for r in result}
    need({(r["program"], r["task"]) for r in result} == {(p, t) for p in PROGRAMS for t in done} and done <= set(tasks) == set(known)
         and len(result) == len(PROGRAMS) * len(done), "one result per program and task")
    need(all(r["gradable"] == str(known[r["task"]]) and r["tried_before"] == str(bool(tasks[r["task"]].get("tried_before"))) for r in result), "marks of the tasks")
    print(len(done), "of", len(tasks), "tasks" + ("" if len(done) == len(tasks) else ": NOT FINISHED YET"))
    sums = {}
    for c in usage:
        have = sums.setdefault((c["program"], c["task"]), [0, 0, 0, 0])
        for n, key in enumerate(("input", "cached", "output")):
            have[n] += int(c[key] or 0)
        have[3] += 1
    commands = [sha(json.dumps(c, separators=(",", ":")).encode()) for c in grading.COMMANDS]
    tests, right = {}, {}
    if a.deepswe:
        import prepare
        tests = {t: sha(prepare.tests_of(a.deepswe, t)) for t in tasks}
        right = {t: sha((a.deepswe / "tasks" / t / "solution" / "solution.patch").read_bytes()) for t in tasks}
    checked = 0
    with tempfile.TemporaryDirectory() as tmp:
        if a.receipts:
            for name in LISTS:
                urllib.request.urlretrieve("https://cathedral.computer/" + name, f"{tmp}/{name}")
        for program in ("known", "known-again", *(PROGRAMS if result else ())):
            z, patches, passed = Evidence(program), {}, 0
            own = not program.startswith("known")
            if not own:
                puts = {t: {e["path"]: e["content_sha256"] for e in json.loads(z.read(f"{t}/evidence.json"))["cathedral_receipts"]["receipts"] if e["action"] == "sandbox.file.put"}
                        for t in tasks}
                rows = [dict(task=t, solved=str(known[t]) if program == "known" else None, patch_sha256=puts[t].get("/work/model.patch"), eval_sha256=puts[t].get("/work/tests.tar")) for t in tasks]
                need(not right or all(r["patch_sha256"] == right[r["task"]] for r in rows), "the known solutions are DeepSWE's")
            else:
                rows = [r for r in result if r["program"] == program]
                for line in (HERE / "predictions" / f"{program}.jsonl").read_text().splitlines():
                    row = json.loads(line)
                    patches[row["instance_id"]] = row["model_patch"].encode("utf-8", "surrogateescape")
            for r in rows:
                task = r["task"]
                if own:
                    used = sums.get((program, task), [0, 0, 0, 0])
                    need([int(r[k]) for k in ("input", "cached", "output", "calls")] == used, f"{program} {task}: tokens")
                    cost = ((used[0] - used[1]) * 0.06 + used[1] * 0.006 + used[2] * 0.24) / 1e6
                    need(abs(cost - float(r["usd"])) < 2e-6, f"{program} {task}: cost")
                    if not patches[task].strip():
                        need(r["solved"] == "False", f"{program} {task}: empty patch")
                        continue
                    need(sha(patches[task]) == r["patch_sha256"], f"{program} {task}: patch")
                need(not tests or tests[task] == r["eval_sha256"], f"{program} {task}: the tests are DeepSWE's")
                most = grading.AGAIN.get(task, 1) if own else 1
                places = gradings(z, task, most)
                need(r["solved"] != "False" or len(places) == most, f"{program} {task}: graded less often than the rules say")
                for place in places:
                    outputs = record(z, place, tasks[task]["image"], commands, r["patch_sha256"], r["eval_sha256"])
                    good = (grading.verdict(z.read(f"{place}/verdict")) or {}).get("reward") == 1
                    need(str(good) == (r["solved"] or str(good) if place == task else "False"), f"{program} {place}: reward")
                    checked += 1
                    if a.receipts:
                        args = []
                        for name in ("evidence.json", *[name for _, name in outputs]):
                            Path(tmp, name).write_bytes(z.read(f"{place}/{name}"))
                        for n, name in outputs:
                            args += ["--stdout", f"{n}={tmp}/{name}"]
                        said = subprocess.run(["ctcli", "receipt", "verify", "--bundle", f"{tmp}/evidence.json", "--trusted-keys-file", f"{tmp}/{LISTS[0]}",
                                               "--approved-list", f"{tmp}/{LISTS[1]}", "--ark-sha256", ARK, *args], capture_output=True, text=True)
                        need(said.returncode == 0, f"{program} {place}: signature\n{said.stdout[-400:]}{said.stderr[-400:]}")
                passed += good
            title = {"known": "The known solutions, first grading", "known-again": "The known solutions, second grading"}.get(program) or NAMES[program]
            print(f"{title}: right, {passed} of {len(rows)} passed")
    print(checked, "signed records fit their patches, tests, rewards and logs" + (", signatures checked" if a.receipts else ""))
    print("ALL RIGHT")


if __name__ == "__main__":
    main()
