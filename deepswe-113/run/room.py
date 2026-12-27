"""A small client for Cathedral's sandboxes: one fresh room per run and per grading.

The key comes from CATHEDRAL_API_KEY and is sent to cathedral.computer only. A lost connection is asked again with the same
idempotency key, so no command ever runs twice."""
import asyncio
import json
import os
import time
import uuid
from urllib.parse import urlencode

import aiohttp

API = "https://cathedral.computer/v1"
SIZE = "sealed-8x16"                     # 8 vCPU, 16 GiB RAM, the same for every run and every grading
LABEL = os.environ.get("ROOM_LABEL", "verified-500")
OURS = {}                                # rooms that still run: id -> label


class RoomError(Exception):
    """The room, not the program in it: could not be made, was lost, did not answer."""


def _http():
    return aiohttp.ClientSession(trust_env=True, cookie_jar=aiohttp.DummyCookieJar())


async def api(method, path, body=None, *, key=None, data=None, timeout=60, tries=5):
    head = {"Authorization": "Bearer " + os.environ["CATHEDRAL_API_KEY"], "User-Agent": "verified-500/1", "X-Cathedral-Unsealed": "1"}
    if key:
        head["Idempotency-Key"] = key
    sent = {"json": body} if data is None else {"data": data}
    if data is not None:
        head["Content-Type"] = "application/octet-stream"
    for n in range(tries):
        try:
            async with _http() as http, http.request(method, API + path, headers=head, allow_redirects=False,
                                                     timeout=aiohttp.ClientTimeout(total=timeout), **sent) as a:
                raw = await a.read()
                try:
                    said = json.loads(raw) if raw else {}
                except ValueError:
                    said = {}
                away = a.status == 404 and said.get("message") == "Application not found"     # the service itself was away
                if (a.status < 500 or said.get("error")) and a.status != 429 and not away:
                    return a.status, said
                why = f"HTTP {a.status}"
        except (aiohttp.ClientError, TimeoutError, OSError) as exc:
            why = type(exc).__name__
        if n < tries - 1:
            await asyncio.sleep((1, 4, 10, 30)[min(n, 3)])
    raise RoomError(f"{method} {path.split('?')[0].split('/')[-1]}: {why}")


async def create(image, *, life=5400, network="internet"):
    """A running room of this image. A busy pool is asked again for up to half an hour."""
    last = ""
    for pause in (0, 20, 40, 60, 120, 240, 480, 900):
        await asyncio.sleep(pause)
        name = "v500-" + uuid.uuid4().hex
        status, said = await api("POST", "/sandboxes", dict(
            template=SIZE, required_hardware="amd_sev_snp", image=image, resources=dict(disk_gib=50), network=network,
            lifetime_seconds=life, max_spend_usd="0.2", labels=dict(project=LABEL, job=name)), key=name)
        room = said.get("id")
        if status not in (200, 201, 202) or not room:
            last = f"HTTP {status} {said.get('error')}"
            if status in (400, 401, 402, 403, 422):
                break
            continue
        OURS[room] = name
        until = time.monotonic() + 900
        while time.monotonic() < until:
            status, said = await api("GET", f"/sandboxes/{room}")
            if said.get("state") == "running" and not said.get("paused"):
                return room
            if said.get("state") not in ("pending", "creating"):
                break
            await asyncio.sleep(1)
        last = f"did not start: {said.get('state')} {said.get('error_code')}"
        await delete(room)
    raise RoomError("no room: " + last)


async def put(room, path, data: bytes):
    status, said = await api("PUT", f"/sandboxes/{room}/files?" + urlencode({"path": path}), data=data, timeout=300)
    if status not in (200, 201, 204):
        raise RoomError(f"file: HTTP {status} {said.get('error')}")


async def run(room, argv, *, seconds, stdin: bytes | None = None):
    """(exit code or None when it ran into ``seconds``, stdout, stderr)."""
    body, key = dict(command=argv, timeout_seconds=int(seconds)), "v500-x-" + uuid.uuid4().hex
    if stdin is not None:
        body["stdin"] = stdin.decode()
    if seconds <= 45:
        until = time.monotonic() + seconds + 60
        while True:
            status, said = await api("POST", f"/sandboxes/{room}/exec", body, key=key, timeout=seconds + 15)
            # After a lost connection the command still runs, and the service asks us to come back for its result (26.12.26: two
            # runs of 80 minutes were thrown away here).
            if status != 409 or (said.get("detail") or {}).get("error") != "exec_in_progress" or time.monotonic() > until:
                break
            await asyncio.sleep(5)
    else:
        status, said = await api("POST", f"/sandboxes/{room}/execs", body, key=key)
        job, until = said.get("exec_id"), time.monotonic() + seconds + 120
        while status in (200, 201, 202) and job:
            status, said = await api("GET", f"/sandboxes/{room}/execs/{job}?wait=25")
            if said.get("state") not in ("pending", "starting", "running"):
                break
            if time.monotonic() > until:
                raise RoomError("a command never ended")
            await asyncio.sleep(0.5)
    if status != 200 or not isinstance(said.get("stdout"), str) or said.get("output_evicted"):
        raise RoomError(f"command: HTTP {status} {said.get('error')}")
    late = said.get("state") in ("timed_out", "timeout") or said.get("timed_out") is True
    return None if late else said.get("exit_code"), said["stdout"].encode(), (said.get("stderr") or "").encode()


async def delete(room):
    try:
        await api("DELETE", f"/sandboxes/{room}", key="v500-d-" + room)
        OURS.pop(room, None)
    except RoomError as exc:
        print("room left:", room[:8], exc, flush=True)


async def evidence(room) -> dict:
    """Cathedral's signed record of a deleted room: which image, files and commands went in, the hash of what came out."""
    for pause in (2, 3, 5, 10, 20, 40):
        await asyncio.sleep(pause)
        status, said = await api("GET", f"/sandboxes/{room}/evidence", timeout=120)
        last = [e.get("action") for e in ((said.get("cathedral_receipts") or {}).get("receipts") or [])][-1:]
        if status == 200 and said.get("complete") and last == ["sandbox.delete"]:
            return said
    raise RoomError(f"evidence: HTTP {status} {said.get('error')} complete={said.get('complete')} last={last}")
