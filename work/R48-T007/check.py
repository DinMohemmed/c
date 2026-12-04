#!/usr/bin/env python3
"""Verification script for R48-T007 (acronym language-specific hints + reference tests)."""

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
EXERCISE_DIR = REPO_ROOT / "exercises" / "practice" / "acronym"
WORK_DIR = REPO_ROOT / "work" / "R48-T007"
HINTS_PATH = EXERCISE_DIR / ".docs" / "hints.md"

EXPECTED_MICRO_OUTPUT = "a-b -> 2\na'b -> 1\n"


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
    assert "abbreviate(" not in stub_state.get("acronym.c", ""), (
        "Learner stub acronym.c appears modified/solved"
    )
    return stub_state


def run_reference_tests(config: dict[str, object]) -> dict[str, object]:
    files = config["files"]
    solution_files: list[str] = files["solution"]
    example_files: list[str] = files["example"]
    test_files: list[str] = files["test"]

    with tempfile.TemporaryDirectory(prefix="r48_t007_test_") as tmp:
        scratch_dir = Path(tmp) / "acronym"
        shutil.copytree(EXERCISE_DIR, scratch_dir, symlinks=True)

        # Substitute maintained example file(s) matching extension into solution file(s)
        for ex_rel in example_files:
            ext = Path(ex_rel).suffix
            target_rel = next((s for s in solution_files if Path(s).suffix == ext), None)
            assert target_rel is not None, f"No matching solution file for {ex_rel}"
            shutil.copy2(scratch_dir / ex_rel, scratch_dir / target_rel)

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


def run_micro_example_from_hints() -> dict[str, object]:
    hints_text = HINTS_PATH.read_text(encoding="utf-8")
    assert "is_first_letter_of_word" in hints_text, "hints.md must reference is_first_letter_of_word"
    assert "https://en.cppreference.com/" in hints_text, "hints.md must link to language reference"

    c_match = re.search(r"```c\n(.*?)\n```", hints_text, flags=re.DOTALL)
    assert c_match is not None, "Could not find C micro-example block in hints.md"
    c_source = c_match.group(1) + "\n"

    out_match = re.search(r"\*\*Expected output:\*\*\s*\n\s*```text\n(.*?)\n```", hints_text, flags=re.DOTALL)
    assert out_match is not None, "Could not find expected output block in hints.md"
    documented_output = out_match.group(1) + "\n"
    assert documented_output == EXPECTED_MICRO_OUTPUT, (
        f"Documented output mismatch:\n{documented_output!r} != {EXPECTED_MICRO_OUTPUT!r}"
    )

    with tempfile.TemporaryDirectory(prefix="r48_t007_micro_") as tmp:
        tmp_dir = Path(tmp)
        src_path = tmp_dir / "micro.c"
        bin_path = tmp_dir / "micro.out"
        src_path.write_text(c_source, encoding="utf-8")

        comp = run_cmd(
            ["cc", "-std=c99", "-Wall", "-Wextra", "-Werror", "-pedantic", "micro.c", "-o", "micro.out"],
            tmp_dir,
        )
        assert comp.returncode == 0, f"Micro-example compile failed:\n{comp.stdout}\n{comp.stderr}"

        run = run_cmd([str(bin_path)], tmp_dir)
        assert run.returncode == 0, f"Micro-example exited {run.returncode}:\n{run.stderr}"
        assert run.stdout == EXPECTED_MICRO_OUTPUT, (
            f"Micro-example output mismatch:\n{run.stdout!r} != {EXPECTED_MICRO_OUTPUT!r}"
        )

    return {"returncode": run.returncode, "output": run.stdout}


def main() -> int:
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    config = json.loads((EXERCISE_DIR / ".meta" / "config.json").read_text(encoding="utf-8"))

    toml_summary = verify_tests_toml()
    stub_state = verify_learner_stub_unsolved(config["files"]["solution"])
    test_run = run_reference_tests(config)
    micro_run = run_micro_example_from_hints()

    # 9 canonical cases + 2 C-specific null/empty string tests in test_acronym.c = 11
    assert test_run["tests_executed"] >= toml_summary["included_count"], (
        f"Executed tests ({test_run['tests_executed']}) < included count ({toml_summary['included_count']})"
    )

    evidence = {
        "task": "R48-T007",
        "exercise": "exercises/practice/acronym",
        "tool_versions": get_tool_versions(),
        "inputs": {
            "config_files": config["files"],
            "tests_toml": toml_summary,
            "hints_file": "exercises/practice/acronym/.docs/hints.md",
        },
        "expected": {
            "tests_executed": 11,
            "failures": 0,
            "ignored": 0,
            "child_exit_code": 0,
            "micro_example_output": EXPECTED_MICRO_OUTPUT,
            "learner_stub_unsolved": True,
        },
        "actual": {
            "tests_executed": test_run["tests_executed"],
            "failures": test_run["failures"],
            "ignored": test_run["ignored"],
            "child_exit_code": test_run["returncode"],
            "micro_example": micro_run,
            "learner_stub_unsolved": True,
            "stub_files": stub_state,
        },
    }

    (WORK_DIR / "evidence.json").write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    (WORK_DIR / "make_test_output.txt").write_text(
        test_run["stdout"] + ("\n" + test_run["stderr"] if test_run["stderr"] else ""),
        encoding="utf-8",
    )
    (WORK_DIR / "micro_example_output.txt").write_text(micro_run["output"], encoding="utf-8")

    print(
        f"PASS: {test_run['tests_executed']} tests executed (0 failures, 0 ignored); "
        f"micro-example matched expected output (a-b -> 2, a'b -> 1)."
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
