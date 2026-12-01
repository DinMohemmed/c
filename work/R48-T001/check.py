#!/usr/bin/env python3
"""Verification script for R48-T001 (grade-school canonical test audit)."""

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
EXERCISE_DIR = REPO_ROOT / "exercises" / "practice" / "grade-school"
WORK_DIR = REPO_ROOT / "work" / "R48-T001"

EXCLUDED_UUIDS = {
    "c125dab7-2a53-492f-a99a-56ad511940d8",
    "a0c7b9b8-0e89-47f8-8b4a-c50f885e79d1",
    "6a03b61e-1211-4783-a3cc-fc7f773fba3f",
}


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
        first_line = (res.stdout or res.stderr).strip().splitlines()[0]
        versions[name] = first_line
    return versions


def verify_tests_toml() -> dict[str, object]:
    toml_path = EXERCISE_DIR / ".meta" / "tests.toml"
    with toml_path.open("rb") as f:
        data = tomllib.load(f)

    total = len(data)
    excluded = {k: v for k, v in data.items() if v.get("include") is False}
    included = {k: v for k, v in data.items() if v.get("include") is not False}

    assert total == 23, f"Expected 23 canonical entries, got {total}"
    assert len(included) == 20, f"Expected 20 included entries, got {len(included)}"
    assert set(excluded.keys()) == EXCLUDED_UUIDS, (
        f"Excluded UUID mismatch: {set(excluded.keys())} != {EXCLUDED_UUIDS}"
    )

    rationales: dict[str, dict[str, str]] = {}
    for uuid in sorted(EXCLUDED_UUIDS):
        entry = excluded[uuid]
        comment = str(entry.get("comment", "")).strip()
        assert comment and comment != "Reimplemented", (
            f"UUID {uuid} lacks a specific rationale comment: {comment!r}"
        )
        assert "student_is_on_roster" in comment or "add_student" in comment, (
            f"UUID {uuid} rationale must cite the relevant C operation: {comment!r}"
        )
        rationales[uuid] = {
            "description": str(entry.get("description", "")),
            "reimplements": str(entry.get("reimplements", "")),
            "comment": comment,
        }

    return {
        "total_cases": total,
        "included_count": len(included),
        "excluded_count": len(excluded),
        "rationales": rationales,
    }


def verify_learner_stub_unsolved(solution_files: list[str]) -> dict[str, str]:
    stub_state: dict[str, str] = {}
    for rel in solution_files:
        content = (EXERCISE_DIR / rel).read_text(encoding="utf-8")
        stub_state[rel] = content.strip()
    assert "add_student" not in stub_state.get("grade_school.c", ""), (
        "Learner stub grade_school.c appears modified/solved"
    )
    assert "add_student" not in stub_state.get("grade_school.h", ""), (
        "Learner stub grade_school.h appears modified/solved"
    )
    return stub_state


def run_reference_tests(config: dict[str, object]) -> dict[str, object]:
    files = config["files"]
    solution_files: list[str] = files["solution"]
    example_files: list[str] = files["example"]
    test_files: list[str] = files["test"]

    assert len(solution_files) == len(example_files), (
        f"Solution/example file count mismatch: {solution_files} vs {example_files}"
    )

    with tempfile.TemporaryDirectory(prefix="r48_t001_") as tmp:
        scratch_dir = Path(tmp) / "grade-school"
        shutil.copytree(EXERCISE_DIR, scratch_dir, symlinks=True)

        # Substitute maintained reference files into solution files in scratch copy only
        for ex_rel, sol_rel in zip(example_files, solution_files):
            shutil.copy2(scratch_dir / ex_rel, scratch_dir / sol_rel)

        # Enable all tests in the scratch copy only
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
    test_run = run_reference_tests(config)

    assert test_run["tests_executed"] == toml_summary["included_count"], (
        f"Executed tests ({test_run['tests_executed']}) != included count ({toml_summary['included_count']})"
    )

    evidence = {
        "task": "R48-T001",
        "exercise": "exercises/practice/grade-school",
        "tool_versions": get_tool_versions(),
        "inputs": {
            "config_files": config["files"],
            "excluded_uuids": sorted(EXCLUDED_UUIDS),
            "counts_before": {"total": 23, "included": 20, "excluded": 3},
            "counts_after": {
                "total": toml_summary["total_cases"],
                "included": toml_summary["included_count"],
                "excluded": toml_summary["excluded_count"],
            },
        },
        "expected": {
            "tests_executed": 20,
            "failures": 0,
            "ignored": 0,
            "child_exit_code": 0,
            "learner_stub_unsolved": True,
        },
        "actual": {
            "tests_executed": test_run["tests_executed"],
            "failures": test_run["failures"],
            "ignored": test_run["ignored"],
            "child_exit_code": test_run["returncode"],
            "learner_stub_unsolved": True,
            "rationales": toml_summary["rationales"],
            "stub_files": stub_state,
        },
    }

    (WORK_DIR / "evidence.json").write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    (WORK_DIR / "make_test_output.txt").write_text(
        test_run["stdout"] + ("\n" + test_run["stderr"] if test_run["stderr"] else ""),
        encoding="utf-8",
    )
    print(
        f"PASS: {test_run['tests_executed']} tests executed, "
        f"{test_run['failures']} failures, {test_run['ignored']} ignored."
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
