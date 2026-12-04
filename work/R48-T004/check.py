#!/usr/bin/env python3
"""Verification script for R48-T004 (difference-of-squares reference refactor)."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
EXERCISE_DIR = REPO_ROOT / "exercises" / "practice" / "difference-of-squares"
WORK_DIR = REPO_ROOT / "work" / "R48-T004"


def run_cmd(cmd: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, cwd=cwd, text=True, capture_output=True, check=False)


def get_tool_versions() -> dict[str, str]:
    versions: dict[str, str] = {}
    for name, cmd in [
        ("python3", ["python3", "--version"]),
        ("make", ["make", "--version"]),
        ("cc", ["cc", "--version"]),
        ("git_head", ["git", "rev-parse", "--short", "HEAD"]),
    ]:
        res = run_cmd(cmd, REPO_ROOT)
        if res.returncode != 0:
            raise RuntimeError(f"Failed to query {name}: {res.stderr.strip()}")
        versions[name] = (res.stdout or res.stderr).strip().splitlines()[0]
    return versions


def verify_tests_toml() -> dict[str, int]:
    toml_path = EXERCISE_DIR / ".meta" / "tests.toml"
    with toml_path.open("rb") as f:
        data = tomllib.load(f)
    total = len(data)
    included = sum(1 for v in data.values() if v.get("include", True) is not False)
    assert total == 9, f"Expected 9 canonical cases, got {total}"
    assert included == 9, f"Expected 9 included cases, got {included}"
    return {"total_cases": total, "included_count": included, "excluded_count": total - included}


def verify_learner_stub_unsolved(solution_files: list[str]) -> dict[str, str]:
    stub_state: dict[str, str] = {}
    for rel in solution_files:
        stub_state[rel] = (EXERCISE_DIR / rel).read_text(encoding="utf-8").strip()
    assert "sum_of_squares" not in stub_state.get("difference_of_squares.c", ""), (
        "Learner stub difference_of_squares.c appears modified/solved"
    )
    return stub_state


def run_reference(config: dict[str, object], override_c_source: str | None = None) -> dict[str, object]:
    files = config["files"]
    solution_files: list[str] = files["solution"]
    example_files: list[str] = files["example"]
    test_files: list[str] = files["test"]

    assert len(solution_files) == len(example_files), (
        f"Solution/example file count mismatch: {solution_files} vs {example_files}"
    )

    with tempfile.TemporaryDirectory(prefix="r48_t004_") as tmp:
        scratch_dir = Path(tmp) / "difference-of-squares"
        shutil.copytree(EXERCISE_DIR, scratch_dir, symlinks=True)

        for ex_rel, sol_rel in zip(example_files, solution_files):
            shutil.copy2(scratch_dir / ex_rel, scratch_dir / sol_rel)

        if override_c_source is not None:
            (scratch_dir / "difference_of_squares.c").write_text(override_c_source, encoding="utf-8")

        for test_rel in test_files:
            test_path = scratch_dir / test_rel
            src = test_path.read_text(encoding="utf-8")
            updated = re.sub(r"^\s*TEST_IGNORE\(\);[^\n]*\n", "", src, flags=re.MULTILINE)
            test_path.write_text(updated, encoding="utf-8")

        res = run_cmd(["make", "test"], scratch_dir)
        combined = (res.stdout + "\n" + res.stderr).strip()
        assert res.returncode == 0, f"make test failed (exit {res.returncode}):\n{combined}"

        match = re.search(r"(\d+)\s+Tests\s+(\d+)\s+Failures\s+(\d+)\s+Ignored", combined)
        assert match is not None, f"Could not parse Unity summary from output:\n{combined}"

        total_tests = int(match.group(1))
        failures = int(match.group(2))
        ignored = int(match.group(3))

        assert total_tests > 0, "Zero-test run detected"
        assert failures == 0, f"Test failures detected: {failures}"
        assert ignored == 0, f"Ignored tests detected: {ignored}"

        return {
            "returncode": res.returncode,
            "tests_executed": total_tests,
            "failures": failures,
            "ignored": ignored,
            "stdout": res.stdout,
            "stderr": res.stderr,
        }


def main() -> int:
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    config = json.loads((EXERCISE_DIR / ".meta" / "config.json").read_text(encoding="utf-8"))

    toml_summary = verify_tests_toml()
    stub_state = verify_learner_stub_unsolved(config["files"]["solution"])

    head_res = run_cmd(
        ["git", "show", "HEAD:exercises/practice/difference-of-squares/.meta/example.c"],
        REPO_ROOT,
    )
    assert head_res.returncode == 0, f"Failed to read HEAD example.c: {head_res.stderr}"

    before_run = run_reference(config, override_c_source=head_res.stdout)
    after_run = run_reference(config, override_c_source=None)

    assert after_run["tests_executed"] == toml_summary["included_count"], (
        f"Executed tests ({after_run['tests_executed']}) != included count ({toml_summary['included_count']})"
    )
    assert before_run["stdout"] == after_run["stdout"], (
        "Before and after test outputs differ!"
    )

    evidence = {
        "task": "R48-T004",
        "exercise": "exercises/practice/difference-of-squares",
        "tool_versions": get_tool_versions(),
        "inputs": {
            "config_files": config["files"],
            "tests_toml": toml_summary,
        },
        "expected": {
            "tests_executed": 9,
            "failures": 0,
            "ignored": 0,
            "child_exit_code": 0,
            "before_after_outputs_agree": True,
            "learner_stub_unsolved": True,
        },
        "actual": {
            "before": {
                "returncode": before_run["returncode"],
                "tests_executed": before_run["tests_executed"],
                "failures": before_run["failures"],
                "ignored": before_run["ignored"],
            },
            "after": {
                "returncode": after_run["returncode"],
                "tests_executed": after_run["tests_executed"],
                "failures": after_run["failures"],
                "ignored": after_run["ignored"],
            },
            "before_after_outputs_agree": before_run["stdout"] == after_run["stdout"],
            "learner_stub_unsolved": True,
            "stub_files": stub_state,
        },
    }

    (WORK_DIR / "evidence.json").write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    (WORK_DIR / "make_test_output.txt").write_text(
        after_run["stdout"] + ("\n" + after_run["stderr"] if after_run["stderr"] else ""),
        encoding="utf-8",
    )
    print(
        f"PASS: before={before_run['tests_executed']} tests, "
        f"after={after_run['tests_executed']} tests (0 failures, 0 ignored; outputs agree)."
    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except AssertionError as exc:
        print(f"ASSERTION FAILED: {exc}", file=sys.stderr)
        raise SystemExit(1)
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
