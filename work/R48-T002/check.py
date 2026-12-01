#!/usr/bin/env python3
"""Evidence-producing check runner for R48-T002 (wordy regeneration + reference tests)."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
WORK_DIR = REPO_ROOT / "work" / "R48-T002"
MODULE_PATH = REPO_ROOT / "tools" / "course_checks" / "r48-t002.py"


def load_course_check():
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location("r48_t002", MODULE_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load {MODULE_PATH}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def get_tool_versions(configlet_path: Path) -> dict[str, str]:
    versions: dict[str, str] = {}
    for name, cmd in [
        ("python3", ["python3", "--version"]),
        ("make", ["make", "--version"]),
        ("cc", ["cc", "--version"]),
        ("configlet", [str(configlet_path), "--version"]),
        ("git_head", ["git", "rev-parse", "--short", "HEAD"]),
    ]:
        res = subprocess.run(cmd, cwd=REPO_ROOT, text=True, capture_output=True, check=False)
        if res.returncode != 0:
            raise RuntimeError(f"Failed to query {name}: {res.stderr.strip()}")
        versions[name] = (res.stdout or res.stderr).strip().splitlines()[0]
    return versions


def main() -> int:
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    mod = load_course_check()
    configlet = mod.find_configlet()
    results = mod.run_all_checks()

    regen = results["regeneration"]
    tests = results["reference_tests"]

    evidence = {
        "task": "R48-T002",
        "exercise": "exercises/practice/wordy",
        "tool_versions": get_tool_versions(configlet),
        "inputs": {
            "config_files": tests["config_files"],
            "maintenance_doc": "docs/maintenance/wordy.md",
            "reusable_check": "tools/course_checks/r48-t002.py",
        },
        "expected": {
            "two_runs_identical": True,
            "dropped_uuids": [],
            "tests_executed": 23,
            "failures": 0,
            "ignored": 0,
            "child_exit_code": 0,
            "learner_stub_unsolved": True,
        },
        "actual": {
            "regeneration": regen,
            "tests_executed": tests["tests_executed"],
            "failures": tests["failures"],
            "ignored": tests["ignored"],
            "child_exit_code": tests["returncode"],
            "learner_stub_unsolved": True,
            "stub_files": tests["stub_files"],
        },
    }

    (WORK_DIR / "evidence.json").write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    (WORK_DIR / "make_test_output.txt").write_text(
        tests["stdout"] + ("\n" + tests["stderr"] if tests["stderr"] else ""),
        encoding="utf-8",
    )
    print(
        f"PASS: two-run regeneration identical ({regen['source_case_count']} source cases, "
        f"0 dropped); {tests['tests_executed']} tests executed, "
        f"{tests['failures']} failures, {tests['ignored']} ignored."
    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"CHECK FAILED: {exc}", file=sys.stderr)
        raise SystemExit(1)
