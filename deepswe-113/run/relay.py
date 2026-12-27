"""Runs INSIDE the room (standard library only): takes the harness's model calls on 127.0.0.1:8787 and lays them into a
folder, from which the host fetches them. It knows no key. ``python3 relay.py <folder>``; ``relay.py wait <folder> <s>``
prints the requests nobody has fetched yet (gzip, base64), waiting for the first one."""
import base64, gzip, itertools, json, os, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
PINGS_AFTER = 100


def put(path, data):
    with open(path + ".part", "wb") as f:
        f.write(data)
    os.replace(path + ".part", path)


def wait(folder, most):
    until = time.time() + most
    while True:
        new = sorted((n for n in os.listdir(folder) if n.endswith(".req")), key=lambda n: int(n[:-4]))
        if new or time.time() > until or os.path.exists(folder + "/over"):
            break
        time.sleep(0.05)
    out = []
    for name in new:
        with open(f"{folder}/{name}", "rb") as f:
            out.append([int(name[:-4]), json.loads(f.read())])
        os.replace(f"{folder}/{name}", f"{folder}/{name[:-4]}.got")
    print(base64.b64encode(gzip.compress(json.dumps([os.path.exists(folder + "/over"), out]).encode())).decode())


def serve(folder):
    count = itertools.count(1)

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *a):
            pass

        def do_GET(self):
            self.answer(b"")

        do_HEAD = do_GET

        def do_POST(self):
            self.answer(self.rfile.read(int(self.headers.get("content-length") or 0)))

        def chunk(self, data):
            self.wfile.write(b"%x\r\n%s\r\n" % (len(data), data))
            self.wfile.flush()

        def answer(self, body):
            n = next(count)
            keep = {k.lower(): v for k, v in self.headers.items() if k.lower().startswith("anthropic-")}
            put(f"{folder}/{n}.req", json.dumps(dict(method=self.command, path=self.path, headers=keep, body=body.decode("utf-8", "replace"))).encode())
            begun, open_, last = time.time(), False, time.time()
            stream = b'"stream":true' in body.replace(b'"stream": true', b'"stream":true')
            while not os.path.exists(f"{folder}/{n}.res"):
                time.sleep(0.03)
                if stream and time.time() - begun > PINGS_AFTER and time.time() - last > 10:
                    if not open_:
                        self.send_response(200); self.send_header("content-type", "text/event-stream"); self.send_header("transfer-encoding", "chunked"); self.end_headers()
                        open_ = True
                    self.chunk(b'event: ping\ndata: {"type": "ping"}\n\n')
                    last = time.time()
            with open(f"{folder}/{n}.res", "rb") as f:
                head, data = f.read().split(b"\n", 1)
            head = json.loads(head)
            if open_:
                if head["status"] != 200:
                    data = b'event: error\ndata: {"type":"error","error":{"type":"overloaded_error","message":"upstream"}}\n\n'
                self.chunk(data); self.wfile.write(b"0\r\n\r\n"); self.wfile.flush()
                return
            self.send_response(head["status"]); self.send_header("content-type", head["type"]); self.send_header("content-length", str(len(data))); self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(data)
    server = ThreadingHTTPServer(("127.0.0.1", 8787), Handler)
    server.daemon_threads = True
    put(f"{folder}/ready", b"1")
    server.serve_forever()


if sys.argv[1] == "wait":
    wait(sys.argv[2], float(sys.argv[3]))
elif sys.argv[1] == "answer":
    put(f"{sys.argv[2]}/{int(sys.argv[3])}.res", gzip.decompress(base64.b64decode(sys.stdin.read())))
else:
    os.makedirs(sys.argv[1], exist_ok=True)
    serve(sys.argv[1])
