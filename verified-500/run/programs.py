"""Claude Code and DeepSeek Harness (dsh) on one SWE-bench task: the real programs from npm, with their own settings.

The room is the task's official image. The project stands at its start commit with the ten commits before it, never one that
came later, and with the image's Python first on the path. The program itself has no internet: it runs in a network namespace
with loopback only. There ``relay.py`` takes its model calls and lays them into a folder, this script fetches them and asks the
model service. So no key is ever in a room."""
import asyncio
import base64
import gzip
import io
import json
import os
import shlex
import tarfile
import time
from pathlib import Path

import aiohttp

import room
from grade import image

HERE = Path(__file__).resolve().parent
MODEL, SERVICE, NODE = "deepseek-v4.1-flash-1214", "https://api.engy.ai", "v24.22.3"
PRICE = dict(new=0.06, cached=0.006, out=0.24)              # USD per million tokens at the service
CREDIT_PAUSES = (5, 15, 30, 60, 120, 240)                   # no credit for a moment: asked again
PY = "/opt/miniconda3/bin/python3"
PROGRAMS = {"claude": "@anthropic-ai/claude-code@2.1.358", "dsh": "@deepseek-ai/dsh@0.3.0-rc.4"}
DSH_PATCH = f"""- id: agent-default-model
  config:
    provider: deepseek-official
    model: {MODEL}
    reasoningEffort: high
"""
ENV = {
    "claude": {"ANTHROPIC_BASE_URL": "http://127.0.0.1:8787", "ANTHROPIC_AUTH_TOKEN": "none", "ANTHROPIC_MODEL": MODEL,
               "ANTHROPIC_DEFAULT_HAIKU_MODEL": MODEL, "ANTHROPIC_DEFAULT_SONNET_MODEL": MODEL, "ANTHROPIC_DEFAULT_OPUS_MODEL": MODEL,
               "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1", "CLAUDE_CODE_EFFORT_LEVEL": "high", "DISABLE_AUTOUPDATER": "1"},
    "dsh": {"DEEPSEEK_BASE_URL": "http://127.0.0.1:8787", "DEEPSEEK_API_KEY": "none", "DSH_HOME": "/work/home/.dsh"},
}
CALL = {
    "claude": ["claude", "-p", "--output-format", "stream-json", "--verbose", "--permission-mode", "bypassPermissions",
               "--disallowedTools", "WebSearch,WebFetch"],
    "dsh": ["dsh", "headless", "--patch", "/work/rl/dsh_patch.yml", "--permission-mode", "danger-full-access",
            "--approval-policy", "never", "--json", "-"],
}


class ServiceError(Exception):
    """The model service, not the program: it refused or did not answer at the end."""


def install(program: str) -> str:
    package = PROGRAMS[program]
    return f"""set -e
export HOME=/root npm_config_cache=/tmp/npmc
mkdir -p /opt/tools /work/repo /work/home /work/rl /run/pk
cd /opt/tools
for i in 1 2 3; do {PY} - <<'P' && break || sleep 3; done
import urllib.request
urllib.request.urlretrieve("https://nodejs.org/dist/{NODE}/node-{NODE}-linux-x64.tar.gz", "/opt/tools/node.tgz")
P
tar -xzf node.tgz --strip-components=1 && rm node.tgz
export PATH=/opt/tools/bin:$PATH
for i in 1 2 3; do npm install -g --no-audit --no-fund {package} > /tmp/npm.log 2>&1 && break || sleep 3; done
rm -rf /tmp/npmc
{CALL[program][0]} --version
"""


def project(sha: str) -> str:
    return f"""set -e
export HOME=/root GIT_CONFIG_NOSYSTEM=1 GIT_TERMINAL_PROMPT=0
git config --global --add safe.directory '*'
cd /testbed
git config uploadpack.allowAnySHA1InWant true
git -c advice.detachedHead=false checkout -q -f {sha} -- .
tar -C /testbed --exclude=./.git -cf - . | tar -C /work/repo -xf -
cd /work/repo
find . -mindepth 2 -name .git -prune -exec rm -rf {{}} +          # a submodule's link to a place that is not here: git would fail
git init -q -b work .
git config user.name dev
git config user.email dev@localhost
git fetch -q --no-tags --depth=10 file:///testbed {sha}
git reset -q --mixed FETCH_HEAD
git checkout -q -f
rm -f .git/FETCH_HEAD
mkdir -p .git/info
git ls-files -o --exclude-standard >> .git/info/exclude
chown -R 1000:1000 /work/repo
rm -rf /testbed
ln -s /work/repo /testbed
ln -s /opt/miniconda3/envs/testbed /work/home/.python
rm -f "$HOME/.gitconfig"
/work/home/.python/bin/python --version
"""


def go(program: str, limit: int) -> str:
    env = {"HOME": "/work/home", "USER": "pk", "LANG": "C.UTF-8", "SHELL": "/bin/bash", "TERM": "dumb", "TMPDIR": "/tmp",
           "PATH": "/work/home/.python/bin:/opt/tools/bin:/usr/local/bin:/usr/bin:/bin", "IS_SANDBOX": "1", **ENV[program]}
    call = shlex.join(["env", "-i", *[f"{k}={v}" for k, v in env.items()], "timeout", "-k", "15", str(limit), *CALL[program]])
    return f"""#!/bin/bash
ip link set lo up 2>/dev/null || {PY} - <<'P'
import fcntl, socket, struct
s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
fcntl.ioctl(s, 0x8914, struct.pack("16sH", b"lo", 0x1 | 0x40))
P
{PY} /work/rl/relay.py /work/rl/x & relay=$!
for i in $(seq 100); do [ -e /work/rl/x/ready ] && break; sleep 0.1; done
{PY} -c "import socket; socket.create_connection(('1.1.1.1', 443), 3)" 2>/dev/null && echo open > /work/rl/net || echo closed > /work/rl/net
cd /work/repo
date +%s > /work/rl/begun
{call} < /work/rl/order.txt > /work/rl/out.jsonl 2> /work/rl/err.txt
echo $? > /work/rl/exit
date +%s > /work/rl/ended
touch /work/rl/x/over
sleep 2; kill $relay
"""


# What the program changed, as git writes it. Files the task's own test patch replaces are left out (RULES.md, "The patch").
GATHER = """cd /work/repo && export HOME=/root && git config --global --add safe.directory '*' && git add -A > /dev/null 2>&1
git diff --cached --no-color --no-ext-diff --binary {base} -- . {without} > /work/rl/candidate.patch
grep -v '"subtype":"thinking_tokens"' /work/rl/out.jsonl > /work/rl/said.jsonl
tar -C /work/rl -czf - candidate.patch said.jsonl err.txt $(cd /work/rl; ls exit net begun ended 2>/dev/null) | base64 -w0"""


async def credit() -> bool:
    """Whether the model service still takes a call of the largest size (it reserves the price of the longest answer first)."""
    body = dict(model=MODEL, messages=[dict(role="user", content="Say ok.")], max_tokens=65_536, thinking=dict(type="disabled"))
    async with aiohttp.ClientSession(trust_env=True) as http:
        for pause in (20, 60, 120, 0):
            try:
                async with http.post(SERVICE + "/v1/chat/completions", json=body, timeout=aiohttp.ClientTimeout(total=120),
                                     headers={"authorization": "Bearer " + os.environ["ENGY_API_KEY"]}) as a:
                    if a.status != 402:
                        return True
            except (aiohttp.ClientError, TimeoutError):
                return True
            await asyncio.sleep(pause)
    return False


async def ask(http, req, log):
    """One model call, whole: status and type in the first line, then the body as the service sent it."""
    began = time.monotonic()
    for pause in (*CREDIT_PAUSES, None):
        try:
            async with http.request(req["method"], SERVICE + req["path"], data=req["body"].encode() or None,
                                    headers={"content-type": "application/json", "authorization": "Bearer " + os.environ["ENGY_API_KEY"], **req["headers"]},
                                    timeout=aiohttp.ClientTimeout(total=900, sock_read=240)) as a:
                status, kind, data = a.status, a.headers.get("content-type") or "application/json", await a.read()
        except (aiohttp.ClientError, TimeoutError) as exc:
            status, kind = 503, "application/json"
            data = json.dumps(dict(type="error", error=dict(type="api_error", message=type(exc).__name__))).encode()
        except asyncio.CancelledError:                      # the time limit came first: it is on the list, without its tokens
            log.append(dict(at=round(time.time() - (time.monotonic() - began), 1), seconds=round(time.monotonic() - began, 1), status=0,
                            model=MODEL, effort=None, input=None, cached=None, output=None))
            raise
        if status != 402 or pause is None:
            break
        await asyncio.sleep(pause)
    use = {}
    for line in data.split(b"\n"):
        if line.startswith(b"data:") and b'"usage"' in line:
            try:
                d = json.loads(line[5:])
            except ValueError:
                continue
            use.update({k: v for k, v in (d.get("usage") or (d.get("message") or {}).get("usage") or {}).items() if isinstance(v, int)})
    if not use and status == 200:                         # an answer that was not streamed
        try:
            use = {k: v for k, v in (json.loads(data).get("usage") or {}).items() if isinstance(v, int)}
        except (ValueError, AttributeError):
            pass
    body = json.loads(req["body"]) if req["body"] else {}
    cached = use.get("cache_read_input_tokens", 0)
    log.append(dict(at=round(time.time() - (time.monotonic() - began), 1), seconds=round(time.monotonic() - began, 1), status=status,
                    model=body.get("model"), effort=(body.get("output_config") or {}).get("effort"),
                    input=use.get("input_tokens", 0) + use.get("cache_creation_input_tokens", 0) + cached if use else None,
                    cached=cached if use else None, output=use.get("output_tokens") if use else None))
    return json.dumps(dict(status=status, type=kind)).encode() + b"\n" + data


def usd(calls) -> float:
    return round(sum(((c["input"] or 0) - (c["cached"] or 0)) * PRICE["new"] + (c["cached"] or 0) * PRICE["cached"]
                     + (c["output"] or 0) * PRICE["out"] for c in calls) / 1e6, 6)


def write(out: Path, *, program, task, version, patch: bytes, calls, seconds, end, began, **more):
    """The same few files for every program: candidate.patch, usage.jsonl and, last, run.json."""
    (out / "candidate.patch").write_bytes(patch)
    (out / "usage.jsonl").write_text("".join(json.dumps(c) + "\n" for c in calls))
    total = {k: sum(c[k] or 0 for c in calls) for k in ("input", "cached", "output")}
    (out / "run.json").write_text(json.dumps(dict(
        program=program, task=task, version=version, began=int(began), seconds=round(seconds, 1), end=end, calls=len(calls),
        calls_without_usage=sum(c["input"] is None for c in calls), **total, usd=usd(calls), **more), indent=1))


async def solve(program: str, task: dict, order: str, without: list[str], out: Path, limit: int) -> None:
    """One run. RoomError and ServiceError: the run says nothing about the program (RULES.md, "Repeats")."""
    base, calls, going, box = task["base_commit"], [], set(), None

    async def sh(script, seconds, stdin=None):
        return await room.run(box, ["bash", "-c", script], seconds=seconds, stdin=stdin)
    try:
        box = await room.create(image(task["instance_id"]), life=limit + 1800)
        code, said, err = await sh(install(program), 900)
        if code != 0:
            raise room.RoomError("install: " + (said + err)[-300:].decode(errors="replace"))
        version = said.decode(errors="replace").strip().splitlines()[-1]
        code, said, err = await sh(project(base), 600)
        if code != 0:
            raise room.RoomError("project: " + (said + err)[-300:].decode(errors="replace"))
        packed = io.BytesIO()
        with tarfile.open(fileobj=packed, mode="w:gz") as t:
            for name, data in {"relay.py": (HERE / "relay.py").read_bytes(), "order.txt": order.encode(), "go.sh": go(program, limit).encode(),
                               "dsh_patch.yml": DSH_PATCH.encode()}.items():
                info = tarfile.TarInfo(name)
                info.size, info.mode = len(data), 0o644
                t.addfile(info, io.BytesIO(data))
        code, _, err = await sh("base64 -d | tar -xz -C /work/rl --no-same-owner", 40, stdin=base64.b64encode(packed.getvalue()))
        if code != 0:
            raise room.RoomError("files: " + err[-300:].decode(errors="replace"))
        await sh("chmod 755 /work /work/rl && mkdir -p /work/rl/x && chown 1000:1000 /work/home && chown -R 1000:1000 /work/rl && chmod 777 /work/rl/x && "
                 "(nohup setsid setpriv --reuid 1000 --regid 1000 --clear-groups --no-new-privs unshare -rn bash /work/rl/go.sh > /work/rl/go.log 2>&1 &)", 40)
        ready, over = time.monotonic(), False
        async with aiohttp.ClientSession(trust_env=True, cookie_jar=aiohttp.DummyCookieJar()) as http:
            async def serve(n, req):
                answer = await ask(http, req, calls)
                await sh(f"{PY} /work/rl/relay.py answer /work/rl/x {n}", 40, stdin=base64.b64encode(gzip.compress(answer)))
            while not over and time.monotonic() - ready < limit + 120:
                code, said, err = await sh(f"{PY} /work/rl/relay.py wait /work/rl/x 20", 40)
                if code != 0:
                    raise room.RoomError("relay: " + err[-300:].decode(errors="replace"))
                if not calls and not going and time.monotonic() - ready > 120:
                    raise room.RoomError("the program never asked the model")
                over, new = json.loads(gzip.decompress(base64.b64decode(said)))
                for n, req in new:
                    job = asyncio.create_task(serve(n, req))
                    going.add(job)
                    job.add_done_callback(going.discard)
        for job in list(going):
            job.cancel()
        await asyncio.gather(*going, return_exceptions=True)
        code, said, err = await sh(GATHER.format(base=base, without=" ".join(shlex.quote(f":(exclude,top){p}") for p in without)), 180)
        found = {}
        with tarfile.open(fileobj=io.BytesIO(base64.b64decode(said))) as t:
            for m in t.getmembers():
                found[m.name] = t.extractfile(m).read()
        word = lambda name: found.get(name, b"").decode().strip()
        end = {"0": "finished", "124": "time limit", "137": "time limit", "": "time limit"}.get(word("exit"), "error " + word("exit"))
        last = max((c for c in calls if c["status"]), key=lambda c: c["at"], default=dict(status=0))["status"]
        if end.startswith("error") and last != 200:
            raise ServiceError(f"{end}, last answer of the model service: {last}")
        if word("net") != "closed":
            raise room.RoomError("the program had internet")
        (out / "said.jsonl.gz").write_bytes(gzip.compress(found["said.jsonl"], mtime=0))
        began = int(word("begun"))
        write(out, program=program, task=task["instance_id"], version=version, patch=found["candidate.patch"], calls=calls, began=began,
              seconds=int(word("ended") or began + limit) - began, end=end)
    finally:
        for job in list(going):
            job.cancel()
        if box:
            await room.delete(box)
