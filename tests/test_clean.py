"""Cleaning a worktree: a folder left read-only does not stop the engine."""

import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ENGINE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "engine")
# Root removes anything; the engine also runs where it cannot (a sandbox that drops capabilities, a plain user).
DROP = "--drop=cap_dac_override,cap_dac_read_search,cap_fowner"


class Clean(unittest.TestCase):
    def test_a_read_only_folder_is_removed_where_git_alone_fails(self):
        if not shutil.which("capsh") or os.geteuid() != 0:
            self.skipTest("needs root and capsh, to run without root's way round file permissions")
        tmp = tempfile.mkdtemp(prefix="rail-clean-")
        self.addCleanup(lambda: subprocess.run(["chmod", "-R", "u+rwx", tmp]) and None or shutil.rmtree(tmp, True))
        subprocess.run(["git", "init", "--quiet"], cwd=tmp, check=True)
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "--quiet",
                        "--allow-empty", "-m", "start"], cwd=tmp, check=True)

        def leave():
            os.makedirs(os.path.join(tmp, "t", "configs"), exist_ok=True)
            with open(os.path.join(tmp, "t", "configs", "keep.yaml"), "w") as f:
                f.write("x\n")
            os.chmod(os.path.join(tmp, "t", "configs"), 0o555)

        leave()
        plain = subprocess.run(["capsh", DROP, "--", "-c", "git clean -fdq"], cwd=tmp, capture_output=True, text=True)
        self.assertNotEqual(plain.returncode, 0, "git removed it: this machine does not show the fault")
        subprocess.run(["chmod", "-R", "u+rwx", os.path.join(tmp, "t")], check=True)
        shutil.rmtree(os.path.join(tmp, "t"))
        leave()
        code = f"import sys; sys.path.insert(0, {ENGINE!r}); from rail import gitx; gitx.clean({tmp!r})"
        done = subprocess.run(["capsh", DROP, "--", "-c", f"{sys.executable} -c {code!r}"], cwd=tmp,
                              capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertFalse(os.path.exists(os.path.join(tmp, "t")))


if __name__ == "__main__":
    unittest.main()
