"""Grades one patch as SWE-bench does, in a fresh room of the task's official image, and keeps Cathedral's signed record.

Nothing of the run that wrote the patch gets in: only the patch itself, ``apply.sh`` and the evaluation script that SWE-bench
4.1.0 makes for the task. ``score.py`` makes those scripts and reads the logs with SWE-bench's own parser.

    python grade.py <predictions.jsonl> <folder with <task>.sh> <out> [--parallel 12]"""
import argparse
import asyncio
import gzip
import hashlib
import json
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
CLEAN = ["/usr/bin/env", "-i", "HOME=/root", "USER=root", "LOGNAME=root", "LANG=C.UTF-8", "TZ=Etc/UTC", "SHELL=/bin/bash",
         "PATH=/opt/miniconda3/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin",
         "PIP_DISABLE_PIP_VERSION_CHECK=1", "/bin/bash", "-o", "pipefail", "-c"]
APPLY = [*CLEAN, "/bin/bash /work/apply.sh /work/candidate.patch 2>&1 | head -c 8388608"]
TEST = [*CLEAN, "timeout -k 10 1800 /bin/bash /work/eval.sh 2>&1 | head -c 8388608"]


def image(task):
    return f"docker.io/swebench/sweb.eval.x86_64.{task.lower().replace('__', '_1776_')}:latest"


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


async def grade(task: str, patch: bytes, script: bytes, out: Path) -> str:
    """Writes state.json, apply.log.gz, test.log.gz and evidence.json.gz into ``out``; a grading that is there already stays."""
    import room                                                  # here, so that check.py needs nothing but Python
    if (out / "state.json").exists():
        return json.loads((out / "state.json").read_text())["state"]
    out.mkdir(parents=True, exist_ok=True)
    begun, row = time.time(), dict(patch_sha256=sha(patch), eval_sha256=sha(script))

    def done(state, **more):
        (out / "state.json").write_text(json.dumps(dict(state=state, **row, **more, seconds=round(time.time() - begun))))
        return state
    if not patch.strip():
        return done("empty patch")
    for attempt in range(1, 4):                 # a lost room says nothing about the patch: graded again in another one
        box = None
        try:
            box = await room.create(image(task), life=3600)
            for name, data in (("candidate.patch", patch), ("apply.sh", (HERE / "apply.sh").read_bytes()), ("eval.sh", script)):
                await room.put(box, "/work/" + name, data)
            code, said, _ = await room.run(box, APPLY, seconds=300)
            (out / "apply.log.gz").write_bytes(gzip.compress(said, mtime=0))
            row.update(apply_exit=code, apply_log_sha256=sha(said))
            if code == 0:
                code, said, _ = await room.run(box, TEST, seconds=2000)
                (out / "test.log.gz").write_bytes(gzip.compress(said, mtime=0))
                row.update(test_exit=code, test_log_sha256=sha(said))
            state = "tested" if row["apply_exit"] == 0 else "does not apply"
            await room.delete(box)
            record, box = await room.evidence(box), None
            (out / "evidence.json.gz").write_bytes(gzip.compress(json.dumps(record, separators=(",", ":")).encode(), mtime=0))
            return done(state, attempt=attempt)
        except room.RoomError as exc:
            (out / "error.txt").open("a").write(f"{attempt}: {str(exc)[:300]}\n")
        finally:
            if box:
                await room.delete(box)
    return "no grade"                           # no state.json: asked again at the next start


async def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("predictions", type=Path)
    ap.add_argument("scripts", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--parallel", type=int, default=12)
    a = ap.parse_args()
    gate = asyncio.Semaphore(a.parallel)

    async def one(row):
        async with gate:
            task = row["instance_id"]
            state = await grade(task, row["model_patch"].encode(), (a.scripts / f"{task}.sh").read_bytes(), a.out / task)
            print(time.strftime("%H:%M:%S"), task, state, flush=True)
    await asyncio.gather(*[one(json.loads(line)) for line in a.predictions.read_text().splitlines()])
    print("GRADED", flush=True)


if __name__ == "__main__":
    asyncio.run(main())
