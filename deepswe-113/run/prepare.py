"""DeepSWE (datacurve-ai/deep-swe, v1.1) for the trainer: draws tasks, fetches their start commits and checks the rooms.

    python prepare.py draw <deep-swe clone> <folder> [--n 10] [--seed 10]     # tasks.json, orders.json, eval/, chosen.json
    python prepare.py fetch <deep-swe clone> <folder>                         # repos/<task>.git out of each task's image
    python prepare.py check <deep-swe clone> <folder>                         # known solution 1, no patch 0, known solution as the agent 1

``<folder>`` is ``<trainer folder>/<SWE_SET>``: PeakMind Code's session reads its tasks there (``swe_tasks.py``), ``run.py`` the
same ones. The order is the task's ``instruction.md`` word for word. No solution and no hidden test ever gets into an agent's
room; ``check`` uses rooms of its own."""
import argparse
import asyncio
import base64
import io
import json
import random
import subprocess
import sys
import tarfile
import time
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "verified500" / "run")]
import place  # noqa: E402


def tests_of(source: Path, name: str) -> bytes:
    """What the grading needs of a task, as one archive with the same bytes each time it is made."""
    packed = io.BytesIO()
    with tarfile.open(fileobj=packed, mode="w", format=tarfile.USTAR_FORMAT) as t:
        for f in ("test.sh", "test.patch", "grader.py", "config.json"):
            data = (source / "tasks" / name / "tests" / f).read_bytes()
            info = tarfile.TarInfo(f)
            info.size, info.mode = len(data), 0o644
            t.addfile(info, io.BytesIO(data))
    return packed.getvalue()


def draw(source: Path, folder: Path, n: int, seed: int) -> None:
    facts = {p.name: tomllib.loads((p / "task.toml").read_text()) for p in sorted((source / "tasks").iterdir()) if (p / "task.toml").exists()}
    names = random.Random(seed).sample(sorted(facts), n)
    rows = [dict(instance_id=name, repo=name, base_commit=facts[name]["metadata"]["base_commit_hash"], half="deep", plain=True, place="/app",
                 image=facts[name]["environment"]["docker_image"], language=facts[name]["metadata"]["language"]) for name in names]
    for sub in ("eval", "repos"):
        (folder / sub).mkdir(parents=True, exist_ok=True)
    for name, data in dict(tasks=rows, chosen=rows, test_files={name: [] for name in names},
                           orders={name: (source / "tasks" / name / "instruction.md").read_text() for name in names}).items():
        (folder / f"{name}.json").write_text(json.dumps(data, indent=1, ensure_ascii=False))
    for name in names:
        (folder / "eval" / f"{name}.sh").write_bytes(tests_of(source, name))
    print(len(rows), {lang: sum(r["language"] == lang for r in rows) for lang in {r["language"] for r in rows}})


async def fetch(folder: Path) -> None:
    import room
    gate = asyncio.Semaphore(4)

    async def one(row):
        async with gate:
            await got(row)

    async def got(row):
        name, store = row["instance_id"], folder / "repos" / f"{row['instance_id']}.git"
        if store.exists():
            return
        box = await room.create(row["image"], life=1200)
        try:
            script = (f"set -e; export HOME=/root; git config --global --add safe.directory '*'; cd /app; git config uploadpack.allowAnySHA1InWant true; "
                      f"S=$(git rev-parse '{row['base_commit']}^{{commit}}'); echo $S; "       # one task names its commit in short
                      f"git init -q --bare /tmp/s.git; cd /tmp/s.git; git fetch -q --no-tags --depth=1 file:///app $S; "
                      f"git update-ref refs/heads/base $S; rm -f FETCH_HEAD; tar -czf /tmp/s.tgz .; split -b 3000000 /tmp/s.tgz /tmp/part.; ls /tmp/part.*")
            code, said, err = await room.run(box, ["bash", "-c", script], seconds=300)
            assert code == 0, err[-300:]
            data = b""
            row["base_commit"], *parts = said.decode().split()
            for part in parts:
                code, piece, _ = await room.run(box, ["base64", "-w0", part], seconds=40)
                data += base64.b64decode(piece)
        finally:
            await room.delete(box)
        store.mkdir(parents=True)
        with tarfile.open(fileobj=io.BytesIO(data)) as t:
            t.extractall(store, filter="data")
        kind = subprocess.run(["git", "--git-dir", str(store), "cat-file", "-t", row["base_commit"]], capture_output=True, text=True).stdout.strip()
        print(name, kind, f"{len(data) / 1e6:.1f} MB", flush=True)
    rows = json.loads((folder / "tasks.json").read_text())
    for r in await asyncio.gather(*[one(r) for r in rows], return_exceptions=True):
        if r:
            print("FAILED", type(r).__name__, str(r)[:300])
    for name in ("tasks", "chosen"):
        (folder / f"{name}.json").write_text(json.dumps(rows, indent=1))


async def check(source: Path, folder: Path, only, kinds, rooms: int) -> None:
    import grading
    gate = asyncio.Semaphore(rooms)

    async def one(row, kind):
        async with gate:
            return await judged(row, kind)

    async def judged(row, kind):
        name = row["instance_id"]
        patch = b"" if kind == "none" else (source / "tasks" / name / "solution" / "solution.patch").read_bytes()
        begun = time.monotonic()
        state = await grading.once(name, patch, tests_of(source, name), folder / "grades" / kind / name, even_empty=True,
                                    image=row["image"], prepare=place.room_script(row["base_commit"], "main") if kind == "agent" else None)
        got = json.loads((folder / "grades" / kind / name / "state.json").read_text()) if state != "no grade" else {}
        return name, kind, state, got.get("reward"), round(time.monotonic() - begun)
    rows = [r for r in json.loads((folder / "tasks.json").read_text()) if not only or r["instance_id"] in only]
    for done in asyncio.as_completed([one(r, kind) for r in rows for kind in kinds
                                      if not (folder / "grades" / kind / r["instance_id"] / "state.json").exists()]):
        try:
            print(*await done, flush=True)
        except Exception as exc:
            print("FAILED", type(exc).__name__, str(exc)[:300], flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("what", choices=("draw", "fetch", "check"))
    ap.add_argument("source", type=Path)
    ap.add_argument("folder", type=Path)
    ap.add_argument("--n", type=int, default=10)
    ap.add_argument("--seed", type=int, default=10)
    ap.add_argument("--tasks", default="")
    ap.add_argument("--kinds", default="known,none,agent")
    ap.add_argument("--rooms", type=int, default=5, help="how many at once: a comparison that is running needs its rooms")
    a = ap.parse_args()
    if a.what == "draw":
        draw(a.source, a.folder, a.n, a.seed)
    elif a.what == "fetch":
        asyncio.run(fetch(a.folder))
    else:
        asyncio.run(check(a.source, a.folder, set(filter(None, a.tasks.split(","))), a.kinds.split(","), a.rooms))
