"""Running a command in a sandbox (bench/sandbox.py): what it sees, what it may reach, and its environment.

Inside, the command sees the machine's programs (/usr, /opt, /etc) and nothing of its data: /tmp, /root, /home, /mnt,
/run, /var/tmp and /srv are empty folders. Back in, at fixed places:
  /mnt/work/NAME   the folders the caller binds: the run's repository, or a grade's copy and its tests
  /mnt/home        the run's own home (Claude Code's settings and session files live there)
  /mnt/cache       the uv cache: the agents' one, or the grader's
  /mnt/ca          the CA bundle of the machine's HTTPS proxy, read-only
  /mnt/auth        the folder of the model's sign-in token, read-only, when the machine has one; it is bound at its
                   own path too, where Claude Code looks for it
  /root/.local     the machine's Python tools (uv, ruff, basedpyright...), read-only
The network is loopback and one port, 3128, an HTTPS proxy that reaches only the hosts bench.egress allows.

Every capability is dropped before the command starts, so it cannot undo any of this, though it runs as root."""

import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile

from . import egress
from .common import BENCH, BenchError

PORT = 3128
MASKS = ("/tmp", "/root", "/home", "/run", "/var/tmp", "/srv")
PASS_ENV = ("LANG", "LC_ALL", "TERM", "TZ", "CLAUDE_CODE_PROVIDER_MANAGED_BY_HOST")
TOKEN_ENV = "CLAUDE_SESSION_INGRESS_TOKEN_FILE"
PATH = "/root/.local/bin:/opt/claude-code/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"


def available():
    return sys.platform.startswith("linux") and os.geteuid() == 0 and all(
        shutil.which(t) for t in ("unshare", "setpriv", "mount"))


def ca_bundle():
    for key in ("SSL_CERT_FILE", "NODE_EXTRA_CA_CERTS", "REQUESTS_CA_BUNDLE"):
        path = os.environ.get(key)
        if path and os.path.isfile(path):
            return path
    return None


class Sandbox:
    """One egress proxy and the settings every command of one chain runs with."""

    def __init__(self, folder, home, cache, log_path, allowed=egress.ALLOWED, uid=None):
        if not available():
            raise BenchError("the sandbox needs Linux, root, unshare, setpriv and mount")
        self.folder, self.home, self.cache = folder, home, cache
        self.uid = uid
        for d in (folder, home, cache):
            os.makedirs(d, exist_ok=True)
        if uid:
            give(home, uid)
            give(cache, uid)
        # The socket's folder is short and outside /tmp, which the sandbox hides: a Unix socket path has 107 bytes.
        self.sock_dir = tempfile.mkdtemp(prefix="rb-", dir="/run" if os.access("/run", os.W_OK) else None)
        os.chmod(self.sock_dir, 0o700)
        self.server = egress.start(os.path.join(self.sock_dir, "egress.sock"), log_path, allowed)

    def close(self):
        self.server.shutdown()
        self.server.server_close()
        shutil.rmtree(self.sock_dir, ignore_errors=True)

    def plan(self, argv, binds, cwd, env):
        mounts = [["tmpfs", "/mnt"]]
        for src, name, *mode in binds:
            mounts.append(["bind", src, name if name.startswith("/mnt/") else f"/mnt/work/{name}", *mode])
        mounts += [["bind", self.home, "/mnt/home"], ["bind", self.cache, "/mnt/cache"],
                   ["bind", self.sock_dir, "/mnt/egress"]]
        ca = ca_bundle()
        if ca:
            mounts.append(["bind", os.path.dirname(os.path.realpath(ca)), "/mnt/ca", "ro"])
        token = os.environ.get(TOKEN_ENV)
        if token and os.path.isfile(token):
            mounts.append(["bind", os.path.dirname(token), "/mnt/auth", "ro"])
        local = os.path.expanduser("~root/.local")
        if os.path.isdir(local):
            mounts.append(["bind", local, "/mnt/.local", "ro"])
        mounts += [["tmpfs", m] for m in MASKS if os.path.isdir(m)]
        if os.path.isdir(local):
            mounts.append(["bind", "/mnt/.local", "/root/.local", "ro"])
        if token and os.path.isfile(token):
            # Claude Code finds its sign-in where the machine put it, not only where the variable points.
            mounts.append(["bind", "/mnt/auth", os.path.dirname(token), "ro"])
        full = {k: os.environ[k] for k in PASS_ENV if k in os.environ}
        proxy = f"http://127.0.0.1:{PORT}"
        full.update(PATH=PATH, HOME="/mnt/home", TMPDIR="/tmp", HTTPS_PROXY=proxy, https_proxy=proxy,
                    NO_PROXY="localhost,127.0.0.1", no_proxy="localhost,127.0.0.1", UV_CACHE_DIR="/mnt/cache/uv",
                    UV_PYTHON_DOWNLOADS="never", UV_LINK_MODE="copy", XDG_CACHE_HOME="/mnt/cache/xdg",
                    GIT_CONFIG_NOSYSTEM="1")
        if ca:
            path = f"/mnt/ca/{os.path.basename(os.path.realpath(ca))}"
            for key in ("SSL_CERT_FILE", "NODE_EXTRA_CA_CERTS", "REQUESTS_CA_BUNDLE", "CURL_CA_BUNDLE",
                        "GIT_SSL_CAINFO", "UV_NATIVE_TLS"):
                full[key] = path if key != "UV_NATIVE_TLS" else "1"
        if token and os.path.isfile(token):
            full[TOKEN_ENV] = token
        full.update(env or {})
        return {"mounts": mounts, "port": PORT, "socket": "/mnt/egress/egress.sock", "env": full, "cwd": cwd,
                "argv": argv, "uid": self.uid}

    def run(self, argv, binds, cwd, env=None, stdin=None, stdout=None, timeout=None):
        """Run argv in the sandbox. binds: [(folder, NAME[, "ro"])], each seen at /mnt/work/NAME, or at NAME when it
        is a path under /mnt; cwd is a path inside. stdin: text or None; stdout: an open file, or None to capture. Returns (exit code or None on timeout,
        output)."""
        fd, plan_path = tempfile.mkstemp(prefix="plan-", suffix=".json", dir=self.folder)
        with os.fdopen(fd, "w") as f:
            json.dump(self.plan(argv, binds, cwd, env), f)
        command = ["unshare", "--pid", "--fork", "--kill-child=SIGKILL", "--mount-proc", "--mount", "--net",
                   "--propagation", "private", sys.executable, "-I", os.path.join(BENCH, "sandbox.py"), plan_path]
        proc = subprocess.Popen(command, stdin=subprocess.PIPE if stdin is not None else subprocess.DEVNULL,
                                stdout=stdout or subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                start_new_session=True)
        try:
            out, _ = proc.communicate(input=stdin, timeout=timeout)
            code = proc.returncode
        except subprocess.TimeoutExpired:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            out, _ = proc.communicate()
            code = None
        finally:
            os.unlink(plan_path)
        return code, out or ""


def give(folder, uid):
    """Make a folder and everything in it the user's, so a sandbox that runs as that user can write there."""
    for base, dirs, files in os.walk(folder):
        for name in [base, *(os.path.join(base, x) for x in dirs + files)]:
            try:
                os.lchown(name, uid, uid)
            except FileNotFoundError:
                pass
