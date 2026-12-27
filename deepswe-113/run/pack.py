"""Puts together what is published: python pack.py <folder> <target>. The transcripts of the programs stay out: they hold the
model's reasoning and whole source files; tool calls are counted in results.csv."""
import csv
import gzip
import hashlib
import json
import shutil
import sys
import zipfile
from pathlib import Path

from score import PROGRAMS

HERE = Path(__file__).resolve().parent
PART = 50


def member(z, name, data):
    info = zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0))             # the same bytes each time it is packed
    info.compress_type = zipfile.ZIP_DEFLATED
    z.writestr(info, data, compresslevel=9)


def evidence(file, places):
    with zipfile.ZipFile(file, "w") as z:
        for place in places:
            for path in sorted(place.glob("*.gz")):
                member(z, f"{place.name}/{path.name[:-3]}", gzip.decompress(path.read_bytes()))


def main():
    folder, target = Path(sys.argv[1]), Path(sys.argv[2])
    target.mkdir(parents=True, exist_ok=True)
    for part in ("run", "predictions", "evidence"):
        shutil.rmtree(target / part, ignore_errors=True)
    shutil.copytree(HERE, target / "run", ignore=shutil.ignore_patterns("__pycache__"))
    for name in ("README.md", "RULES.md", "check.py", "protocol.json"):
        shutil.copyfile(HERE.parent / name, target / name)
    shutil.copyfile(folder / "tasks.json", target / "tasks.json")
    if (folder / "gradable.json").exists():                          # known before the first run
        shutil.copyfile(folder / "gradable.json", target / "gradable.json")
    if (folder / "results.csv").exists():
        shutil.copytree(folder / "predictions", target / "predictions")
        for name in ("results.csv", "usage.csv.gz", "tables.md"):
            shutil.copyfile(folder / name, target / name)
        with (target / "repeats.csv").open("w", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(("program", "task", "at", "why"))
            for path in sorted((folder / "runs").glob("*/*/repeats.jsonl")):
                for line in path.read_text().splitlines():
                    w.writerow((path.parent.parent.name, path.parent.name, json.loads(line)["at"], json.loads(line)["why"]))
    grades, order = folder / "grades", [t["instance_id"] for t in json.loads((folder / "tasks.json").read_text())]
    if (grades / "known").exists():
        evidence(target / "evidence-known.zip", sorted(p.parent for p in (grades / "known").glob("*/state.json")))
    if (folder / "results.csv").exists():                            # 50 tasks to a file: what is complete does not change again
        done = {row["task"] for row in csv.DictReader((folder / "results.csv").read_text().splitlines())}
        (target / "evidence").mkdir(exist_ok=True)
        for program in PROGRAMS:
            for start in range(0, len(order), PART):
                places = [grades / program / t for t in order[start:start + PART] if t in done]
                if places:
                    evidence(target / "evidence" / f"{program}-{start // PART + 1:02}.zip", places)
    files = sorted(p for p in target.rglob("*") if p.is_file() and p.name != "SHA256SUMS" and "__pycache__" not in p.parts)
    (target / "SHA256SUMS").write_text("".join(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(target).as_posix()}\n" for p in files))
    print(len(files), "files,", round(sum(p.stat().st_size for p in files) / 1e6, 1), "MB")


if __name__ == "__main__":
    main()
