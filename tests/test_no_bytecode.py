"""Rail's own scripts are files of the project's repository (.rail/engine), and the engine runs them from the main
checkout. A script that imports another one must leave no compiled file beside it: an untracked `__pycache__` there
shows in the person's `git status`."""

import glob
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ENGINE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "engine")


class NoBytecode(unittest.TestCase):
    def test_no_script_of_the_engine_leaves_a_compiled_file_beside_it(self):
        with tempfile.TemporaryDirectory(prefix="rail-test-") as tmp:
            engine = os.path.join(tmp, "engine")
            shutil.copytree(ENGINE, engine, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
            empty = os.path.join(tmp, "empty")
            os.makedirs(empty)
            # No tool is on PATH, so each script ends early. Its imports are at its top and have run by then.
            env = {"PATH": empty, "HOME": tmp}
            scripts = sorted(glob.glob(os.path.join(engine, "sensors", "*.py")))
            self.assertGreater(len(scripts), 10)
            for script in scripts:
                subprocess.run([sys.executable, script], cwd=empty, env=env, stdin=subprocess.DEVNULL,
                               capture_output=True, timeout=120)
                left = [os.path.relpath(os.path.join(folder, name), engine)
                        for folder, _, names in os.walk(engine) for name in names if name.endswith(".pyc")]
                self.assertEqual(left, [], os.path.basename(script))


if __name__ == "__main__":
    unittest.main()
