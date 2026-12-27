"""Grades one DeepSWE patch in a fresh room of the task's image with the task's own ``tests/test.sh``, without network, and keeps
Cathedral's signed record: which image, patch, tests and commands went in, the hash of what came out.

Nothing of the run that wrote the patch gets in. ``reward.json`` is what DeepSWE's own ``grader.py`` says about it.

With ``prepare`` (the agent's place) the same tests run there as uid 1000: do they pass with the right patch, an agent can test
its work as the grading does."""
import gzip
import hashlib
import json
import shlex
import time
from pathlib import Path

LOOP = """import fcntl,socket,struct
s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
fcntl.ioctl(s,0x8914,struct.pack("16sH",b"lo",0x41))"""
FILES = ("mkdir -p /tests /logs/artifacts /logs/verifier && tar -C /tests -xf /work/tests.tar && cp /work/model.patch /logs/artifacts/ && "
         "chmod +x /tests/test.sh && git config --global --add safe.directory '*'")
INSIDE = f"python3 -c {shlex.quote(LOOP)}; timeout -k 10 1800 bash /tests/test.sh > /logs/out.txt 2>&1; echo $? > /logs/exit"
TESTS = ["unshare", "-rn", "bash", "-c", INSIDE]
VERDICT = ["bash", "-c", "cat /logs/exit; cat /logs/verifier/reward.json 2>/dev/null || cat /logs/verifier/reward.txt"]
LOG = ["bash", "-c", "tail -c 3000000 /logs/out.txt"]
COMMANDS = (["bash", "-c", FILES], TESTS, VERDICT, LOG)
COUNTS = ("reward", "f2p_passed", "f2p_total", "p2p_passed", "p2p_total", "apply_failed")
IMAGES = {}
# One test of this task loads the whole library and has five seconds for it. The known solution missed that in 1 of 6 gradings. So
# a patch that fails here is graded again, up to so many gradings, and one that passes is enough (RULES.md, "Grading").
AGAIN = {"dynamodb-toolbox-lazy-recursive-schemas": 3}


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def verdict(said: bytes) -> dict | None:
    """What DeepSWE's grader wrote; None: it wrote nothing that can be read."""
    try:
        found = json.loads(said.decode().partition("\n")[2])
    except ValueError:
        return None
    return found if isinstance(found, dict) else None


async def grade(task: str, patch: bytes, tests: bytes, out: Path) -> str:
    """``once``; for a task of ``AGAIN`` until one grading passes. ``out`` holds the one that counts, ``<out>~1`` and so on the
    ones before it that failed."""
    if (out / "state.json").exists():
        return await once(task, patch, tests, out)
    for n in range(1, AGAIN.get(task, 1) if patch.strip() else 1):
        place = out.with_name(f"{out.name}~{n}")
        state = await once(task, patch, tests, place)
        if state == "no grade":
            return state
        if json.loads((place / "state.json").read_text())["reward"] == 1:
            place.rename(out)
            return state
    return await once(task, patch, tests, out)


async def once(task: str, patch: bytes, tests: bytes, out: Path, *, image=None, prepare=None, even_empty=False) -> str:
    """Writes state.json, verdict.gz, test.log.gz and evidence.json.gz into ``out``; a grading that is there already stays. Tests
    that end twice without a reward, at their limit or broken by the patch, count as failed ("no reward")."""
    import room                                                  # here, so that check.py needs nothing but Python
    if (out / "state.json").exists():
        return json.loads((out / "state.json").read_text())["state"]
    out.mkdir(parents=True, exist_ok=True)
    begun, silent, row = time.time(), 0, dict(patch_sha256=sha(patch), eval_sha256=sha(tests))

    def done(state, **more):
        (out / "state.json").write_text(json.dumps(dict(state=state, **row, **more, seconds=round(time.time() - begun)), indent=1))
        return state
    if not patch.strip() and not even_empty:
        return done("empty patch", reward=0)
    for attempt in range(1, 4):                 # a lost room says nothing about the patch: graded again in another one
        box = None
        try:
            box = await room.create(image or IMAGES[task], life=3600)
            if prepare:
                code, said, err = await room.run(box, ["bash", "-c", prepare], seconds=900)
                if code:
                    raise room.RoomError("place: " + (said + err)[-300:].decode(errors="replace"))
            await room.put(box, "/work/model.patch", patch)
            await room.put(box, "/work/tests.tar", tests)
            code, _, err = await room.run(box, ["bash", "-c", FILES + ("; chown -R 1000:1000 /logs" if prepare else "")], seconds=60)
            if code:
                raise room.RoomError("files: " + err[-300:].decode(errors="replace"))
            line = TESTS
            if prepare:
                line = ["env", "HOME=/work/home", "GIT_CONFIG_COUNT=1", "GIT_CONFIG_KEY_0=safe.directory", "GIT_CONFIG_VALUE_0=*",
                        "setpriv", "--reuid=1000", "--regid=1000", "--clear-groups", "--no-new-privs", "--", *TESTS]
            await room.run(box, line, seconds=1900)
            _, said, _ = await room.run(box, VERDICT, seconds=40)
            _, log, _ = await room.run(box, LOG, seconds=40)
            (out / "verdict.gz").write_bytes(gzip.compress(said, mtime=0))
            (out / "test.log.gz").write_bytes(gzip.compress(log, mtime=0))
            found, ended = verdict(said), said.decode(errors="replace").partition("\n")[0]
            if found is None:
                silent += ended.isdigit()
                if silent < 2:
                    raise room.RoomError(f"no reward: {said[:100]!r}")
            row.update(verdict_sha256=sha(said), test_log_sha256=sha(log))
            await room.delete(box)
            record, box = await room.evidence(box), None
            (out / "evidence.json.gz").write_bytes(gzip.compress(json.dumps(record, separators=(",", ":")).encode(), mtime=0))
            return done("tested" if found else "no reward", attempt=attempt, exit=ended,
                        **{k: found.get(k) for k in COUNTS} if found else dict(reward=0))
        except room.RoomError as exc:
            with (out / "error.txt").open("a") as f:
                f.write(f"{attempt}: {str(exc)[:300]}\n")
        finally:
            if box:
                await room.delete(box)
    return "no grade"                           # no state.json: asked again at the next start
