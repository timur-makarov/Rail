"""The egress proxy: the one way out of a sandbox. It listens on a Unix socket (the sandbox's relay reaches it from
inside the network namespace) and speaks HTTP CONNECT. A CONNECT to an allowed host is tunnelled, through the
machine's own HTTPS proxy when it has one ($HTTPS_PROXY), else directly; anything else is answered 403. It never sees
inside a tunnel. Each CONNECT is logged as one JSON line: host, port, allowed.

The allowed hosts are the model API, the Python package index and deps.dev (where Rail's ship looks up each dependency
a change adds), so an agent can call its model and add a package, and cannot reach a forge, a web page or the problem
set."""

import json
import os
import socket
import socketserver
import threading
import time
import urllib.parse

ALLOWED = ("api.anthropic.com", "pypi.org", "files.pythonhosted.org", "api.deps.dev")


def upstream_proxy():
    url = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")
    if not url:
        return None
    parts = urllib.parse.urlsplit(url)
    return parts.hostname, parts.port or 80


def pipe(a, b):
    try:
        while True:
            data = a.recv(65536)
            if not data:
                break
            b.sendall(data)
    except OSError:
        pass
    finally:
        for s in (a, b):
            try:
                s.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass


def read_head(conn):
    data = b""
    while b"\r\n\r\n" not in data and len(data) < 65536:
        chunk = conn.recv(4096)
        if not chunk:
            break
        data += chunk
    head, _, rest = data.partition(b"\r\n\r\n")
    return head.decode("latin-1"), rest


class Handler(socketserver.BaseRequestHandler):
    def handle(self):
        conn = self.request
        head, rest = read_head(conn)
        first = head.split("\r\n", 1)[0].split()
        if len(first) < 2 or first[0].upper() != "CONNECT":
            self.server.record(first[1] if len(first) > 1 else "?", 0, False)
            conn.sendall(b"HTTP/1.1 405 Method Not Allowed\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
            return
        host, _, port = first[1].rpartition(":")
        host, port = host.strip("[]").lower(), int(port or 443)
        allowed = host in self.server.allowed
        self.server.record(host, port, allowed)
        if not allowed:
            conn.sendall(b"HTTP/1.1 403 Forbidden\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
            return
        try:
            up = self.server.open(host, port)
        except OSError:
            conn.sendall(b"HTTP/1.1 502 Bad Gateway\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
            return
        conn.sendall(b"HTTP/1.1 200 Connection established\r\n\r\n")
        if rest:
            up.sendall(rest)
        t = threading.Thread(target=pipe, args=(up, conn), daemon=True)
        t.start()
        pipe(conn, up)
        t.join()


class Server(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
    daemon_threads = True

    def __init__(self, path, log_path, allowed=ALLOWED):
        if os.path.exists(path):
            os.unlink(path)
        super().__init__(path, Handler)
        os.chmod(path, 0o600)
        self.allowed = set(allowed)
        self.log_path = log_path
        self.lock = threading.Lock()
        self.upstream = upstream_proxy()

    def get_request(self):
        request, _ = super().get_request()
        return request, ("unix", 0)

    def record(self, host, port, allowed):
        if not self.log_path:
            return
        with self.lock, open(self.log_path, "a") as f:
            f.write(json.dumps({"at": round(time.time()), "host": host, "port": port, "allowed": allowed}) + "\n")

    def open(self, host, port):
        if not self.upstream:
            return socket.create_connection((host, port), timeout=60)
        up = socket.create_connection(self.upstream, timeout=60)
        up.sendall(f"CONNECT {host}:{port} HTTP/1.1\r\nHost: {host}:{port}\r\n\r\n".encode())
        head, rest = read_head(up)
        status = head.split("\r\n", 1)[0].split()
        if len(status) < 2 or status[1] != "200":
            up.close()
            raise OSError(f"upstream proxy: {head[:80]}")
        up.settimeout(None)
        return up


def start(path, log_path, allowed=ALLOWED):
    """An egress proxy on the Unix socket at `path`, serving in a thread. Returns the server; .shutdown() ends it."""
    server = Server(path, log_path, allowed)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def refused(log_path):
    """The hosts a run was refused, with counts."""
    out = {}
    try:
        with open(log_path) as f:
            for line in f:
                try:
                    e = json.loads(line)
                except ValueError:
                    continue
                if not e.get("allowed"):
                    out[e["host"]] = out.get(e["host"], 0) + 1
    except OSError:
        pass
    return out
