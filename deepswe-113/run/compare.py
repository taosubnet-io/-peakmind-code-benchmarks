"""Lets the three programs solve the same tasks at the same time and grades every patch.

    python compare.py <folder> [--first 500] [--at-once 12] [--limit 3600]

A task starts for all three programs in the same moment, each in a room of its own; its place becomes free when all three are
through. So every program meets the same hour and the same load of the model service. ``<folder>`` is what ``score.py prepare``
left. What is there already stays: started again, it goes on where it stopped; a file STOP in the folder lets what runs end and
starts nothing new. PeakMind Code's program is not public; it is
called through PEAKMIND_COMMAND with the same order and the same limit and writes the same files."""
import argparse
import asyncio
import json
import os
import shlex
import sys
import time
from pathlib import Path

import programs
from grade import grade
from room import RoomError
from score import PROGRAMS

ORDER = ("Resolve this GitHub issue in the repository:\n\n{issue}\n\nThe library's newer release or upstream fix is not available "
         "in this environment; solve it in the repository.")
REPEATS, DOWN, PAUSE_S = 3, 12, 120


def say(*words):
    print(time.strftime("%H:%M:%S", time.gmtime()), *words, flush=True)


async def peakmind(task, order, without, out, limit):
    (out / "task.json").write_text(json.dumps(dict(task=task, order=order, without=without, limit=limit)))
    job = await asyncio.create_subprocess_exec(*shlex.split(os.environ["PEAKMIND_COMMAND"]), str(out),
                                               stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)
    said = (await job.communicate())[0].decode(errors="replace").strip()
    (out / "task.json").unlink()
    if job.returncode == 75:                              # the program says itself: the room or the model service, not me
        raise RoomError(said[-300:])
    if job.returncode or not (out / "run.json").exists():
        raise RoomError(f"runner ended with {job.returncode}: {said[-300:]}")


async def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("folder", type=Path)
    ap.add_argument("--first", type=int, default=500)
    ap.add_argument("--tasks", default="")
    ap.add_argument("--at-once", type=int, default=12)
    ap.add_argument("--limit", type=int, default=3600)
    a = ap.parse_args()
    folder = a.folder.resolve()
    tasks = json.loads((folder / "tasks.json").read_text())
    tasks = [t for t in tasks if t["instance_id"] in a.tasks.split(",")] if a.tasks else tasks[:a.first]
    issues, without = (json.loads((folder / f"{name}.json").read_text()) for name in ("orders", "test_files"))
    places, graders, grading, broke, failures = asyncio.Semaphore(a.at_once), asyncio.Semaphore(12), set(), asyncio.Event(), []

    async def judged(program, name):
        async with graders:
            state = await grade(name, (folder / "runs" / program / name / "candidate.patch").read_bytes(),
                                (folder / "eval" / f"{name}.sh").read_bytes(), folder / "grades" / program / name)
            say(program, name, "graded:", state)

    async def one(program, task):
        name = task["instance_id"]
        out = folder / "runs" / program / name
        out.mkdir(parents=True, exist_ok=True)
        repeats = out / "repeats.jsonl"
        while not (out / "run.json").exists():
            before = len(repeats.read_text().splitlines()) if repeats.exists() else 0
            if before > REPEATS:
                programs.write(out, program=program, task=name, version="", patch=b"", calls=[], began=time.time(), seconds=0, end="never ran")
                break
            if broke.is_set():
                return
            order = ORDER.format(issue=issues[name])
            try:
                if program == "peakmind":
                    await peakmind(task, order, without[name], out, a.limit)
                else:
                    await programs.solve(program, task, order, without[name], out, a.limit)
            except (RoomError, programs.ServiceError) as exc:
                say(program, name, "again:", str(exc)[:200])
                # No credit at one of the two services: nothing after this would be a run, and this is nobody's try.
                if "HTTP 402" in str(exc) or (type(exc) is not RoomError or "model_" in str(exc)) and not await programs.credit():
                    broke.set()
                    return
                failures.append(program)
                if len(failures) >= DOWN:                 # an outage, not bad luck: it may not use up the repeats of every task
                    broke.set()
                with repeats.open("a") as f:
                    f.write(json.dumps(dict(at=int(time.time()), why=f"{type(exc).__name__}: {str(exc)[:300]}")) + "\n")
                await asyncio.sleep(PAUSE_S)              # in an outage the other runs fail meanwhile, and all of it stops
            else:
                failures.clear()
        row = json.loads((out / "run.json").read_text())
        if "attempts" not in row:
            row["attempts"] = 1 + (len(repeats.read_text().splitlines()) if repeats.exists() else 0)
            (out / "run.json").write_text(json.dumps(row, indent=1))
            say(program, name, row["end"], f"{row['seconds']:.0f} s, {row['calls']} calls, {100 * row['usd']:.2f} ct")
        job = asyncio.create_task(judged(program, name))
        grading.add(job)
        job.add_done_callback(grading.discard)

    async def together(n, task):
        async with places:
            if n < a.at_once:
                await asyncio.sleep(5 * n)                # not all rooms in the same second
            if not broke.is_set() and not (folder / "STOP").exists():
                await asyncio.gather(*[one(program, task) for program in PROGRAMS])
    await asyncio.gather(*[together(n, t) for n, t in enumerate(tasks)])
    while grading:
        await asyncio.gather(*grading)
    if broke.is_set():
        say("STOPPED: no credit or an outage (model service or rooms). Start again to go on.")
        sys.exit(2)
    say("STOPPED by hand" if (folder / "STOP").exists() else "OVER")


if __name__ == "__main__":
    asyncio.run(main())
