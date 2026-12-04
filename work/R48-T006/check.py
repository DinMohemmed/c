#!/usr/bin/env python3
"""Verification script for R48-T006 (triangle approach comparison)."""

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
EXERCISE_DIR = REPO_ROOT / "exercises" / "practice" / "triangle"
WORK_DIR = REPO_ROOT / "work" / "R48-T006"
ALT_SOURCE = WORK_DIR / "alternative_triangle.c"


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
    assert total == 21, f"Expected 21 canonical cases, got {total}"
    assert included == 21, f"Expected 21 included cases, got {included}"
    return {"total_cases": total, "included_count": included, "excluded_count": total - included}


def verify_learner_stub_unsolved(solution_files: list[str]) -> dict[str, str]:
    stub_state: dict[str, str] = {}
    for rel in solution_files:
        stub_state[rel] = (EXERCISE_DIR / rel).read_text(encoding="utf-8").strip()
    assert "is_equilateral" not in stub_state.get("triangle.c", ""), (
        "Learner stub triangle.c appears modified/solved"
    )
    return stub_state


def run_implementation(config: dict[str, object], override_c_path: Path | None = None) -> dict[str, object]:
    files = config["files"]
    solution_files: list[str] = files["solution"]
    example_files: list[str] = files["example"]
    test_files: list[str] = files["test"]

    assert len(solution_files) == len(example_files), (
        f"Solution/example file count mismatch: {solution_files} vs {example_files}"
    )

    with tempfile.TemporaryDirectory(prefix="r48_t006_") as tmp:
        scratch_dir = Path(tmp) / "triangle"
        shutil.copytree(EXERCISE_DIR, scratch_dir, symlinks=True)

        for ex_rel, sol_rel in zip(example_files, solution_files):
            shutil.copy2(scratch_dir / ex_rel, scratch_dir / sol_rel)

        if override_c_path is not None:
            shutil.copy2(override_c_path, scratch_dir / "triangle.c")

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

    ref_run = run_implementation(config, override_c_path=None)
    alt_run = run_implementation(config, override_c_path=ALT_SOURCE)

    assert ref_run["tests_executed"] == toml_summary["included_count"], (
        f"Reference tests ({ref_run['tests_executed']}) != included count ({toml_summary['included_count']})"
    )
    assert alt_run["tests_executed"] == toml_summary["included_count"], (
        f"Alternative tests ({alt_run['tests_executed']}) != included count ({toml_summary['included_count']})"
    )
    assert ref_run["stdout"] == alt_run["stdout"], (
        "Reference and alternative test outputs differ!"
    )

    evidence = {
        "task": "R48-T006",
        "exercise": "exercises/practice/triangle",
        "tool_versions": get_tool_versions(),
        "inputs": {
            "config_files": config["files"],
            "tests_toml": toml_summary,
            "reference_source": "exercises/practice/triangle/.meta/example.c",
            "alternative_source": "work/R48-T006/alternative_triangle.c",
        },
        "expected": {
            "tests_executed": 21,
            "failures": 0,
            "ignored": 0,
            "child_exit_code": 0,
            "outputs_agree": True,
            "learner_stub_unsolved": True,
        },
        "actual": {
            "reference": {
                "returncode": ref_run["returncode"],
                "tests_executed": ref_run["tests_executed"],
                "failures": ref_run["failures"],
                "ignored": ref_run["ignored"],
            },
            "alternative": {
                "returncode": alt_run["returncode"],
                "tests_executed": alt_run["tests_executed"],
                "failures": alt_run["failures"],
                "ignored": alt_run["ignored"],
            },
            "outputs_agree": ref_run["stdout"] == alt_run["stdout"],
            "learner_stub_unsolved": True,
            "stub_files": stub_state,
        },
    }

    (WORK_DIR / "evidence.json").write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    (WORK_DIR / "reference_test_output.txt").write_text(
        ref_run["stdout"] + ("\n" + ref_run["stderr"] if ref_run["stderr"] else ""),
        encoding="utf-8",
    )
    (WORK_DIR / "alternative_test_output.txt").write_text(
        alt_run["stdout"] + ("\n" + alt_run["stderr"] if alt_run["stderr"] else ""),
        encoding="utf-8",
    )

    print(
        f"PASS: reference={ref_run['tests_executed']} tests, "
        f"alternative={alt_run['tests_executed']} tests (0 failures, 0 ignored; outputs agree)."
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
