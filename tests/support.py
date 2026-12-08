"""Shared paths, production entry points and offline process fixtures."""
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent.parent
TESTS = ROOT / "tests"
SKILL = ROOT / "skills" / "precode-architect"
SCRIPT = SKILL / "scripts" / "render_blueprint.py"
FIXTURE = SKILL / "evals" / "files" / "idle-mining.blueprint.json"
sys.path.insert(0, str(SCRIPT.parent))
import render_blueprint as renderer


def sample():
    return json.loads(FIXTURE.read_bytes())


def encoded(value):
    return json.dumps(value, ensure_ascii=True).encode("ascii")


def run_cli(*args, data=None, cwd=None, env=None):
    return subprocess.run([sys.executable, "-B", str(SCRIPT), *map(str, args)],
                          input=data, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          cwd=cwd, env={**os.environ, **(env or {})}, check=False)


def repository_files():
    for folder, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in (".git", "__pycache__")]
        for name in files:
            if name != ".DS_Store":
                yield Path(folder) / name


class ContractCase(unittest.TestCase):
    def delivered(self, path):
        self.assertTrue(path.is_file(), f"Required repository file has not been delivered: {path.relative_to(ROOT)}")
        return path

    def envelope(self, result, exit_code=0):
        self.assertEqual(result.returncode, exit_code, (result.stdout, result.stderr))
        self.assertEqual(result.stderr, b"")
        self.assertTrue(result.stdout.endswith(b"\n"))
        self.assertEqual(len(result.stdout.split(b"\n")), 2)
        return json.loads(result.stdout)
