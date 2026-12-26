"""Checks the published results. Nothing a program wrote is executed.

    python3 -I check.py                                 # hashes, sums, tables, signed records against patches and logs
    python3 -I check.py --receipts                      # also the signatures (needs Cathedral's ctcli and internet)
    python3 -I check.py --swebench verified.parquet     # also judges every log again (needs swebench==4.1.0 and pyarrow)"""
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
    """The logs and signed records of one program, 50 tasks to a file."""
    def __init__(self, program):
        files = [HERE / "evidence-known.zip"] if program == "known" else sorted((HERE / "evidence").glob(f"{program}-*.zip"))
        self.zips = [zipfile.ZipFile(f) for f in files]
        self.where = {name: z for z in self.zips for name in z.namelist()}

    def read(self, name):
        need(name in self.where, f"{name}: no evidence")
        return self.where[name].read(name)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        for z in self.zips:
            z.close()


def record(z, task, image, commands, patch, script):
    """The signed events of one grading: exactly this image, these files and commands, and what came out is the log."""
    read = lambda name: z.read(f"{task}/{name}")
    events = json.loads(read("evidence.json"))["cathedral_receipts"]["receipts"]
    named = lambda action: [e for e in events if e["action"] == action]
    need(events[0]["action"] == "sandbox.create" and events[0]["image"] == image, f"{task}: image")
    need({e["path"]: e["content_sha256"] for e in named("sandbox.file.put")} == {
        "/work/candidate.patch": patch, "/work/apply.sh": sha((HERE / "run/apply.sh").read_bytes()), "/work/eval.sh": script}, f"{task}: files")
    ends, logs = named("sandbox.exec.finish"), ["apply.log", "test.log"]
    need([e["command_sha256"] for e in named("sandbox.exec.start")] == commands[:len(ends)] and len(ends) in (1, 2), f"{task}: commands")
    need(all(e["stdout_sha256"] == sha(read(name)) for e, name in zip(ends, logs)), f"{task}: log")
    need((ends[0]["exit_code"] == 0) == (len(ends) == 2), f"{task}: patch applied")
    return [(e["n"], name) for e, name in zip(ends, logs)]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--receipts", action="store_true")
    ap.add_argument("--swebench", type=Path)
    a = ap.parse_args()
    listed = dict(reversed(line.split("  ", 1)) for line in (HERE / "SHA256SUMS").read_text().splitlines())
    need(all(sha((HERE / name).read_bytes()) == digest for name, digest in listed.items()), "SHA256SUMS")
    print(len(listed), "files are the published ones")
    from score import NAMES, PROGRAMS, tables
    import grade
    tasks = {t["instance_id"]: t for t in json.loads((HERE / "tasks.json").read_text())}
    result, usage = [], []
    if (HERE / "results.csv").exists():
        result = list(csv.DictReader((HERE / "results.csv").read_text().splitlines()))
        usage = csv.DictReader(gzip.decompress((HERE / "usage.csv.gz").read_bytes()).decode().splitlines())
        need(tables(result) == (HERE / "tables.md").read_text(), "tables.md")
    done = {r["task"] for r in result}
    need({(r["program"], r["task"]) for r in result} == {(p, t) for p in PROGRAMS for t in done} and done <= set(tasks)
         and len(result) == len(PROGRAMS) * len(done), "one result per program and task")
    print(len(done), "of", len(tasks), "tasks" + ("" if len(done) == len(tasks) else ": NOT FINISHED YET"))
    sums = {}
    for c in usage:
        have = sums.setdefault((c["program"], c["task"]), [0, 0, 0, 0])
        for n, key in enumerate(("input", "cached", "output")):
            have[n] += int(c[key] or 0)
        have[3] += 1
    commands = [sha(json.dumps(c, separators=(",", ":")).encode()) for c in (grade.APPLY, grade.TEST)]
    checked, specs = 0, {}
    if a.swebench:
        import score
        found = score.rows(a.swebench)
        specs = {name: score.spec_for(found[name]) for name in tasks}
    with tempfile.TemporaryDirectory() as tmp:
        if a.receipts:
            for name in LISTS:
                urllib.request.urlretrieve("https://cathedral.computer/" + name, f"{tmp}/{name}")
        known = json.loads((HERE / "gradable.json").read_text())
        need(all(r["gradable"] == str(known[r["task"]]) for r in result) and set(known) == set(tasks), "gradable.json")
        for program in (*(PROGRAMS if result else []), *(["known"] if a.swebench else [])):         # the known solutions stand in the dataset only
            patches = {}
            if program == "known":
                rows = [dict(task=t, resolved=str(good), patch_sha256=sha(found[t]["patch"].encode()),
                             eval_sha256=sha(specs[t].eval_script.encode())) for t, good in known.items()]
                patches = {t: found[t]["patch"].encode() for t in known}
            else:
                rows = [r for r in result if r["program"] == program]
                for line in (HERE / "predictions" / f"{program}.jsonl").read_text().splitlines():
                    row = json.loads(line)
                    patches[row["instance_id"]] = row["model_patch"].encode("utf-8", "surrogateescape")
            with Evidence(program) as z:
                for r in rows:
                    task = r["task"]
                    if program != "known":
                        used = sums.get((program, task), [0, 0, 0, 0])
                        need([int(r[k]) for k in ("input", "cached", "output", "calls")] == used, f"{program} {task}: tokens")
                        cost = ((used[0] - used[1]) * 0.06 + used[1] * 0.006 + used[2] * 0.24) / 1e6
                        need(abs(cost - float(r["usd"])) < 2e-6, f"{program} {task}: cost")
                    if not patches[task].strip():
                        need(r["resolved"] == "False", f"{program} {task}: empty patch")
                        continue
                    need(sha(patches[task]) == r["patch_sha256"], f"{program} {task}: patch")
                    logs = record(z, task, grade.image(task), commands, r["patch_sha256"], r["eval_sha256"])
                    checked += 1
                    if a.swebench:
                        need(sha(specs[task].eval_script.encode()) == r["eval_sha256"], f"{task}: evaluation script")
                        good = False
                        if len(logs) == 2:
                            from swebench.harness.grading import get_eval_report
                            Path(tmp, "log").write_bytes(z.read(f"{task}/test.log"))
                            good = get_eval_report(specs[task], dict(instance_id=task, model_name_or_path="x", model_patch="x"), f"{tmp}/log",
                                                   include_tests_status=True)[task]["resolved"]
                        need(str(bool(good)) == r["resolved"], f"{program} {task}: judged again")
                    if a.receipts:
                        args = []
                        for name in ("evidence.json", *[log for _, log in logs]):
                            Path(tmp, name).write_bytes(z.read(f"{task}/{name}"))
                        for n, log in logs:
                            args += ["--stdout", f"{n}={tmp}/{log}"]
                        said = subprocess.run(["ctcli", "receipt", "verify", "--bundle", f"{tmp}/evidence.json", "--trusted-keys-file", f"{tmp}/{LISTS[0]}",
                                               "--approved-list", f"{tmp}/{LISTS[1]}", "--ark-sha256", ARK, "--require-outputs", *args],
                                              capture_output=True, text=True)
                        need(said.returncode == 0, f"{program} {task}: signature\n{said.stdout[-400:]}{said.stderr[-400:]}")
            print(NAMES.get(program, "The known solutions' grading"), "is right")
    print(checked, "signed records fit their patches, scripts and logs" + (", signatures checked" if a.receipts else "")
          + (", every log judged again" if a.swebench else ""))
    print("ALL RIGHT")


if __name__ == "__main__":
    main()
