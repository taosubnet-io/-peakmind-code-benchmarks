"""Puts together what is published: python publish.py <folder> <target>. The transcripts of the programs stay out: they hold the
model's reasoning and whole source files; every model call is listed in usage.csv.gz."""
import csv
import hashlib
import json
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SHARED = HERE.parent / "verified500" / "run"
sys.path[:0] = [str(HERE), str(SHARED)]
from pack import evidence  # noqa: E402
from results import PROGRAMS  # noqa: E402

PART = 40
OURS = ("run.py", "prepare.py", "place.py", "grading.py", "kept_thoughts.py", "results.py", "publish.py")
THEIRS = ("compare.py", "programs.py", "relay.py", "room.py", "score.py", "grade.py", "pack.py")          # as in ../verified-500/run


def main():
    folder, target = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    target.mkdir(parents=True, exist_ok=True)
    for part in ("run", "predictions", "evidence"):
        shutil.rmtree(target / part, ignore_errors=True)
    (target / "run").mkdir()
    for home, names in ((HERE, OURS), (SHARED, THEIRS)):
        for name in names:
            shutil.copyfile(home / name, target / "run" / name)
    for path in sorted((HERE / "public").iterdir()):
        shutil.copyfile(path, target / path.name)
    shutil.copyfile(folder / "tasks.json", target / "tasks.json")
    if (folder / "gradable.json").exists():                          # known before the first run
        shutil.copyfile(folder / "gradable.json", target / "gradable.json")
    grades, order = folder / "grades", [t["instance_id"] for t in json.loads((folder / "tasks.json").read_text())]
    for kind in ("known", "known-again"):                            # the known solutions, graded twice before the first run
        evidence(target / f"evidence-{kind}.zip", sorted(p.parent for p in (grades / kind).glob("*/state.json")))
    if (folder / "results.csv").exists():                            # a file holds 40 tasks: what is complete does not change again
        shutil.copytree(folder / "predictions", target / "predictions")
        for name in ("results.csv", "usage.csv.gz", "tables.md"):
            shutil.copyfile(folder / name, target / name)
        with (target / "repeats.csv").open("w", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(("program", "task", "at", "why"))
            for path in sorted(p for program in PROGRAMS for p in (folder / "runs" / program).glob("*/repeats.jsonl")):
                for line in path.read_text().splitlines():
                    w.writerow((path.parent.parent.name, path.parent.name, json.loads(line)["at"], json.loads(line)["why"]))
        done = {row["task"] for row in csv.DictReader((folder / "results.csv").read_text().splitlines())}
        (target / "evidence").mkdir()
        for program in PROGRAMS:
            for start in range(0, len(order), PART):
                places = [p for t in order[start:start + PART] if t in done for p in (*sorted((grades / program).glob(f"{t}~*")), grades / program / t)]
                if places:
                    evidence(target / "evidence" / f"{program}-{start // PART + 1:02}.zip", places)
    files = sorted(p for p in target.rglob("*") if p.is_file() and p.name != "SHA256SUMS" and "__pycache__" not in p.parts)
    (target / "SHA256SUMS").write_text("".join(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(target).as_posix()}\n" for p in files))
    print(len(files), "files,", round(sum(p.stat().st_size for p in files) / 1e6, 1), "MB")


if __name__ == "__main__":
    main()
