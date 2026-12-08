"""The sandbox every agent run and every grade runs in. The machine runs as root, so the sandbox does not rely on
file modes: it takes the folders away.

`bench.isolation` starts this file under `unshare --pid --fork --kill-child --mount-proc --mount --net
--propagation private`, so it is process 1 of a new process namespace, with a mount namespace and a network namespace
of its own. Then it:

1. brings loopback up (nothing else exists in the network namespace);
2. carries out the plan's mount steps in order: `tmpfs PATH` lays an empty folder over PATH, which hides what was
   there (the problem set, the results, other runs, this machine's sessions); `bind SRC DEST [ro]` makes SRC visible
   at DEST (the run's own repository, its home, the tools);
3. listens on 127.0.0.1:PORT and joins each connection to the egress proxy's Unix socket (bench.egress), which lets
   through only the hosts it allows: the model API, the Python package index and deps.dev;
4. runs the command with every capability dropped (bounding set empty, no_new_privs), so it can neither undo a mount,
   nor enter another namespace, nor read another process's root through /proc; with "uid" in the plan, as that user
   (the grader runs the tests as an ordinary user, as the problem set's own runner does).

When this process ends, the kernel ends every process in the namespace, so a timeout leaves nothing running.

  python3 sandbox.py PLAN.json     (PLAN: {"mounts": [...], "port": N, "socket": PATH, "env": {...}, "cwd": PATH,
                                            "argv": [...]})"""

import fcntl
import json
import os
import socket
import struct
import subprocess
import sys
import threading

SIOCGIFFLAGS, SIOCSIFFLAGS, IFF_UP = 0x8913, 0x8914, 0x1


def loopback_up():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        ifr = struct.pack("16sH", b"lo", 0)
        flags = struct.unpack("16sH", fcntl.ioctl(s.fileno(), SIOCGIFFLAGS, ifr)[:18])[1]
        fcntl.ioctl(s.fileno(), SIOCSIFFLAGS, struct.pack("16sH", b"lo", flags | IFF_UP))
    finally:
        s.close()


def mount(*args):
    done = subprocess.run(["mount", *args], capture_output=True, text=True)
    if done.returncode != 0:
        raise SystemExit(f"sandbox: mount {' '.join(args)}: {done.stderr.strip()}")


def apply(step):
    kind = step[0]
    if kind == "tmpfs":
        os.makedirs(step[1], exist_ok=True)
        mount("-t", "tmpfs", "-o", "mode=1777" if step[1] == "/tmp" else "mode=755", "tmpfs", step[1])
    elif kind == "bind":
        src, dest = step[1], step[2]
        if os.path.isdir(src):
            os.makedirs(dest, exist_ok=True)
        else:
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            open(dest, "a").close()
        mount("--bind", src, dest)
        if len(step) > 3 and step[3] == "ro":
            mount("-o", "remount,bind,ro", dest)
    elif kind == "mkdir":
        os.makedirs(step[1], exist_ok=True)
    else:
        raise SystemExit(f"sandbox: unknown mount step {kind}")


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


def relay(port, sock_path):
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind(("127.0.0.1", port))
    listener.listen(64)

    def serve():
        while True:
            try:
                client, _ = listener.accept()
            except OSError:
                return
            upstream = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            try:
                upstream.connect(sock_path)
            except OSError:
                client.close()
                upstream.close()
                continue
            for a, b in ((client, upstream), (upstream, client)):
                threading.Thread(target=pipe, args=(a, b), daemon=True).start()

    threading.Thread(target=serve, daemon=True).start()


def main(path):
    with open(path) as f:
        plan = json.load(f)
    loopback_up()
    for step in plan["mounts"]:
        apply(step)
    if plan.get("port"):
        relay(plan["port"], plan["socket"])
    who = [f"--reuid={plan['uid']}", f"--regid={plan['uid']}", "--clear-groups"] if plan.get("uid") else []
    argv = ["setpriv", *who, "--bounding-set=-all", "--inh-caps=-all", "--no-new-privs", "--", *plan["argv"]]
    stdin = open(plan["stdin"]) if plan.get("stdin") else None
    proc = subprocess.Popen(argv, cwd=plan["cwd"], env=plan["env"], stdin=stdin)
    try:
        return proc.wait()
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
