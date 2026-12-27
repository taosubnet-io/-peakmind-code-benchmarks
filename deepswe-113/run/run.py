"""PeakMind Code and Claude Code on the same DeepSWE tasks at the same time (``verified500/run/compare.py`` with DeepSWE's images,
its orders word for word, its own tests and its limit of three hours).

    python run.py <folder> [--at-once 5] [--limit 10800] [--tasks a,b]        # <folder>: what prepare.py made, or a copy with runs/

Called like ``compare.py``: ENGY_API_KEY, CATHEDRAL_API_KEY, PEAKMIND_COMMAND."""
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "verified500" / "run")]
import compare  # noqa: E402
import grading  # noqa: E402
import kept_thoughts  # noqa: E402
import place  # noqa: E402
import programs  # noqa: E402

PATH_500 = "PATH=/work/home/.python/bin:/opt/tools/bin:/usr/local/bin:/usr/bin:/bin "
_go = programs.go


def install(program: str) -> str:
    """The program from npm into a folder of its own; Node is the image's, as the project's tests need it."""
    return f"""set -e
export HOME=/root npm_config_cache=/tmp/npmc
mkdir -p /opt/tools /work/repo /work/home /work/rl /run/pk
for i in 1 2 3; do npm install -g --prefix /opt/tools --no-audit --no-fund {programs.PROGRAMS[program]} > /tmp/npm.log 2>&1 && break || sleep 3; done
rm -rf /tmp/npmc
export PATH=$PATH:/opt/tools/bin
{programs.CALL[program][0]} --version
"""


def go(program: str, limit: int) -> str:
    """The start script of ``programs.go``, but the program keeps the settings of the task's image, as the grading does."""
    before, found, rest = _go(program, limit).partition(PATH_500)
    assert found and "\nenv -i " in before
    return before.replace("\nenv -i ", "\nenv -u HOSTNAME -u OLDPWD -u SHLVL ") + 'PATH="$PATH:/opt/tools/bin" ' + rest


_ask = programs.ask


async def ask(http, req, log):
    """A model call of Claude Code at the address that keeps the model's earlier thoughts (``kept_thoughts.py``); any other as it is."""
    if req["method"] != "POST" or not req["path"].startswith("/v1/messages") or "count_tokens" in req["path"]:
        return await _ask(http, req, log)
    body = json.loads(req["body"])
    answer = await _ask(http, dict(method="POST", path=kept_thoughts.PATH, headers={}, body=json.dumps(kept_thoughts.to_chat(body), ensure_ascii=False)), log)
    head, data = answer.split(b"\n", 1)
    if json.loads(head)["status"] != 200:
        return answer
    try:
        got = kept_thoughts.read(data)
    except ValueError as exc:                              # it broke off in the middle: Claude Code asks again, as at any overloaded service
        log[-1]["status"] = 529
        return json.dumps(dict(status=529, type="application/json")).encode() + b"\n" + json.dumps(
            dict(type="error", error=dict(type="overloaded_error", message=str(exc)[:200]))).encode()
    u = kept_thoughts.usage(got["usage"])
    log[-1].update(effort=(body.get("output_config") or {}).get("effort"), cached=u["cache_read_input_tokens"], output=u["output_tokens"],
                   input=u["input_tokens"] + u["cache_creation_input_tokens"] + u["cache_read_input_tokens"])
    if body.get("stream"):
        return json.dumps(dict(status=200, type="text/event-stream; charset=utf-8")).encode() + b"\n" + kept_thoughts.to_stream(got, body["model"])
    return json.dumps(dict(status=200, type="application/json")).encode() + b"\n" + json.dumps(kept_thoughts.whole(got, body["model"])).encode()


def main():
    folder = Path(sys.argv[1]).resolve()
    images = {row["instance_id"]: row["image"] for row in json.loads((folder / "tasks.json").read_text())}
    grading.IMAGES.update(images)
    compare.ORDER, compare.PROGRAMS, compare.grade = "{issue}", tuple(os.environ.get("DEEP_PROGRAMS", "peakmind,claude").split(",")), grading.grade
    # These images set PYTHONUNBUFFERED: a long line then goes out in one write, and what the pipe does not take is lost
    # (26.12.26: Claude Code's first request came in half).
    programs.PY = "env -u PYTHONUNBUFFERED /usr/local/bin/python3"
    programs.image, programs.install, programs.go = images.__getitem__, install, go
    programs.ask = ask
    programs.project = lambda sha: place.room_script(sha, "main")
    if "--limit" not in sys.argv:
        sys.argv += ["--limit", "10800"]
    compare.asyncio.run(compare.main())


if __name__ == "__main__":
    main()
