"""Time how Rail works out a tree's projects (rail docs languages) on a generated monorepo: FILES files over PROJECTS
projects of the four languages, the JavaScript ones in a pnpm workspace, the Python ones in a uv workspace, the Rust
ones in a Cargo workspace and the Go ones in a go.work, and one file in a hundred in folders inside no project.

    python3 tests/large_tree.py DIR FILES PROJECTS

DIR is made the first time and reused. No model and no network."""

import json
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "engine"))
from rail import layout  # noqa: E402


def write(root, path, text):
    os.makedirs(os.path.dirname(os.path.join(root, path)), exist_ok=True)
    with open(os.path.join(root, path), "w") as f:
        f.write(text)


def make(root, files, projects):
    os.makedirs(root)
    subprocess.run(["git", "init", "--quiet", "-b", "main"], cwd=root, check=True)
    write(root, "pnpm-workspace.yaml", "packages:\n  - js/*\n")
    write(root, "package.json", json.dumps({"name": "root", "private": True}))
    write(root, "pyproject.toml", '[tool.uv.workspace]\nmembers = ["py/*"]\n')
    write(root, "Cargo.toml", '[workspace]\nmembers = ["rs/*"]\n')
    modules, per = [], files // projects
    for n in range(projects):
        kind = ("js", "py", "rs", "go")[n % 4]
        folder = f"{kind}/p{n}"
        if kind == "js":
            uses = {f"p{n - 4}": "workspace:*"} if n >= 4 else {}
            write(root, f"{folder}/package.json", json.dumps({"name": f"p{n}", "dependencies": uses}))
            write(root, f"{folder}/tsconfig.json", "{}")
        elif kind == "py":
            write(root, f"{folder}/pyproject.toml", f'[project]\nname = "p{n}"\nversion = "0"\n')
        elif kind == "rs":
            write(root, f"{folder}/Cargo.toml", f'[package]\nname = "p{n}"\nversion = "0.1.0"\n')
        else:
            write(root, f"{folder}/go.mod", f"module example.com/p{n}\n\ngo 1.22\n")
            modules.append(folder)
        for i in range(per):
            # One file in a hundred goes into a folder of loose files that no project holds.
            path = f"assets/p{n}/f{i}.svg" if i % 100 == 99 else f"{folder}/src/m{i // 50}/f{i}.txt"
            write(root, path, "x\n")
    write(root, "go.work", "go 1.22\n\nuse (\n" + "".join(f"\t./{m}\n" for m in modules) + ")\n")
    subprocess.run("git add -A && git -c user.email=t@t -c user.name=t commit --quiet -m tree", shell=True, cwd=root,
                   check=True)


def main():
    root, files, projects = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    if not os.path.exists(os.path.join(root, ".git")):
        make(root, files, projects)
    tracked = len(subprocess.run(["git", "ls-files"], cwd=root, capture_output=True, text=True).stdout.splitlines())
    for label, tree in (("a commit's tree", lambda: layout.at(root, "HEAD")), ("the checkout", lambda: layout.checkout(root))):
        best = None
        for _ in range(3):
            began = time.perf_counter()
            found = layout.Layout(tree(), {})
            took = time.perf_counter() - began
            best = took if best is None else min(best, took)
        print(f"{tracked} tracked files, {len(found.projects)} projects, {label}: {best:.2f} s (best of 3)")
    began = time.perf_counter()
    loose = found.unanswered()
    print(f"the folders inside no project: {time.perf_counter() - began:.2f} s, {len(loose)} folders")


if __name__ == "__main__":
    main()
