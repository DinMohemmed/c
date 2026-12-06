#!/usr/bin/env python3
"""Verification script for R48-T010 (two-fer contract walkthrough & reference tests)."""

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
EXERCISE_DIR = REPO_ROOT / "exercises" / "practice" / "two-fer"
WORK_DIR = REPO_ROOT / "work" / "R48-T010"
HINTS_PATH = EXERCISE_DIR / ".docs" / "hints.md"

NAMED_CASES = [
    ("1cf3e15a-a3d7-4a87-aeb3-ba1b43bc8dce", "test_no_name_given", None, "One for you, one for me."),
    ("b4c6dbb8-b4fb-42c2-bafd-10785abe7709", "test_a_name_given", "Alice", "One for Alice, one for me."),
    ("3549048d-1a6e-4653-9a79-b0bda163e8d5", "test_another_name_given", "Bob", "One for Bob, one for me."),
]

PROBE_C_SOURCE = r"""
#include "two_fer.h"
#include <stdio.h>

int main(void)
{
   char buf[100];
   two_fer(buf, NULL);
   printf("NULL|%s\n", buf);
   two_fer(buf, "Alice");
   printf("Alice|%s\n", buf);
   two_fer(buf, "Bob");
   printf("Bob|%s\n", buf);
   return 0;
}
"""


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
    assert total == 3, f"Expected 3 canonical entries, got {total}"
    assert included == 3, f"Expected 3 included entries, got {included}"
    for uuid, _, _, _ in NAMED_CASES:
        assert uuid in data, f"Missing expected UUID {uuid} in tests.toml"
    return {"total_cases": total, "included_count": included, "excluded_count": total - included}


def verify_hints_doc() -> bool:
    assert HINTS_PATH.exists(), f"Missing {HINTS_PATH}"
    text = HINTS_PATH.read_text(encoding="utf-8")
    for uuid, _, name, expected in NAMED_CASES:
        assert uuid in text, f"hints.md missing UUID {uuid}"
        assert expected in text, f"hints.md missing expected output {expected!r}"
        if name is not None:
            assert name in text, f"hints.md missing input {name!r}"
    assert "Unspecified" in text, "hints.md must explicitly document unspecified behavior"
    return True


def verify_learner_stub_unsolved(solution_files: list[str]) -> tuple[dict[str, str], bool, int]:
    stub_state: dict[str, str] = {}
    for rel in solution_files:
        stub_state[rel] = (EXERCISE_DIR / rel).read_text(encoding="utf-8").strip()
    stub_unmodified = "two_fer(" not in stub_state.get("two_fer.c", "")

    with tempfile.TemporaryDirectory(prefix="r48_t010_stub_") as tmp:
        scratch_dir = Path(tmp) / "two-fer"
        shutil.copytree(EXERCISE_DIR, scratch_dir, symlinks=True)
        stub_res = run_cmd(["make", "test"], scratch_dir)

    learner_stub_unsolved = stub_unmodified and (stub_res.returncode != 0)
    assert learner_stub_unsolved, (
        "Learner stub two_fer.c appears modified/solved "
        f"(unmodified={stub_unmodified}, rc={stub_res.returncode})"
    )
    return stub_state, learner_stub_unsolved, stub_res.returncode


def run_reference_tests(config: dict[str, object]) -> dict[str, object]:
    files = config["files"]
    solution_files: list[str] = files["solution"]
    example_files: list[str] = files["example"]
    test_files: list[str] = files["test"]

    assert len(solution_files) == len(example_files), (
        f"Solution/example file count mismatch: {solution_files} vs {example_files}"
    )

    with tempfile.TemporaryDirectory(prefix="r48_t010_") as tmp:
        scratch_dir = Path(tmp) / "two-fer"
        shutil.copytree(EXERCISE_DIR, scratch_dir, symlinks=True)

        for ex_rel, sol_rel in zip(example_files, solution_files):
            shutil.copy2(scratch_dir / ex_rel, scratch_dir / sol_rel)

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

        named_passed: dict[str, bool] = {}
        for _, test_fn, _, _ in NAMED_CASES:
            named_passed[test_fn] = bool(
                re.search(rf"^.*:{re.escape(test_fn)}:.*PASS", res.stdout, re.MULTILINE)
            )
            assert named_passed[test_fn], f"Named test {test_fn} did not pass"

        # Compile and run the direct C probe for the 3 named inputs in the scratch dir
        probe_c = scratch_dir / "probe.c"
        probe_c.write_text(PROBE_C_SOURCE, encoding="utf-8")
        comp = run_cmd(
            ["cc", "-std=c99", "-Wall", "-Wextra", "-Werror", "-pedantic", "two_fer.c", "probe.c", "-o", "probe.out"],
            scratch_dir,
        )
        assert comp.returncode == 0, f"Probe compile failed:\n{comp.stdout}\n{comp.stderr}"
        probe_run = run_cmd(["./probe.out"], scratch_dir)
        assert probe_run.returncode == 0, f"Probe exited {probe_run.returncode}:\n{probe_run.stderr}"

        probe_outputs: dict[str, str] = {}
        for line in probe_run.stdout.strip().splitlines():
            key, val = line.split("|", 1)
            probe_outputs[key] = val

        for _, _, name, expected in NAMED_CASES:
            key = "NULL" if name is None else name
            assert probe_outputs.get(key) == expected, (
                f"Probe mismatch for {key}: {probe_outputs.get(key)!r} != {expected!r}"
            )

        return {
            "returncode": res.returncode,
            "tests_executed": total_tests,
            "failures": failures,
            "ignored": ignored,
            "named_tests_passed": named_passed,
            "probe_outputs": probe_outputs,
            "stdout": res.stdout,
            "stderr": res.stderr,
        }


def main() -> int:
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    config = json.loads((EXERCISE_DIR / ".meta" / "config.json").read_text(encoding="utf-8"))

    toml_summary = verify_tests_toml()
    hints_valid = verify_hints_doc()
    stub_state, learner_stub_unsolved, stub_rc = verify_learner_stub_unsolved(config["files"]["solution"])
    test_run = run_reference_tests(config)

    assert test_run["tests_executed"] == toml_summary["included_count"], (
        f"Executed tests ({test_run['tests_executed']}) != included count ({toml_summary['included_count']})"
    )

    evidence = {
        "task": "R48-T010",
        "exercise": "exercises/practice/two-fer",
        "tool_versions": get_tool_versions(),
        "inputs": {
            "config_files": config["files"],
            "tests_toml": toml_summary,
            "hints_file": "exercises/practice/two-fer/.docs/hints.md",
            "named_cases": [
                {
                    "uuid": uuid,
                    "test_function": test_fn,
                    "name_arg": "NULL" if name is None else name,
                    "expected_output": expected,
                }
                for uuid, test_fn, name, expected in NAMED_CASES
            ],
        },
        "expected": {
            "tests_executed": 3,
            "failures": 0,
            "ignored": 0,
            "child_exit_code": 0,
            "hints_valid": True,
            "learner_stub_unsolved": True,
        },
        "actual": {
            "tests_executed": test_run["tests_executed"],
            "failures": test_run["failures"],
            "ignored": test_run["ignored"],
            "child_exit_code": test_run["returncode"],
            "named_tests_passed": test_run["named_tests_passed"],
            "probe_outputs": test_run["probe_outputs"],
            "hints_valid": hints_valid,
            "learner_stub_unsolved": learner_stub_unsolved,
            "unchanged_stub_make_test_returncode": stub_rc,
            "stub_files": stub_state,
        },
    }

    (WORK_DIR / "evidence.json").write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    (WORK_DIR / "make_test_output.txt").write_text(
        test_run["stdout"] + ("\n" + test_run["stderr"] if test_run["stderr"] else ""),
        encoding="utf-8",
    )

    print(
        f"PASS: {test_run['tests_executed']} tests executed (0 failures, 0 ignored); "
        f"stub check exited {stub_rc}; 3/3 probe outputs matched."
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
