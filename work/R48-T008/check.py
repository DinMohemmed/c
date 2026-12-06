#!/usr/bin/env python3
"""Verification script for R48-T008 (queen-attack metadata + reference tests)."""

from __future__ import annotations

import importlib.util
import json
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
EXERCISE_DIR = REPO_ROOT / "exercises" / "practice" / "queen-attack"
WORK_DIR = REPO_ROOT / "work" / "R48-T008"
MODULE_PATH = REPO_ROOT / "tools" / "course_checks" / "r48-t008.py"


def load_course_check():
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location("r48_t008", MODULE_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load {MODULE_PATH}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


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
    excluded = total - included
    assert total == 13, f"Expected 13 canonical entries, got {total}"
    assert included == 8 and excluded == 5, (
        f"Expected 8 included / 5 excluded, got {included}/{excluded}"
    )
    return {"total_cases": total, "included_count": included, "excluded_count": excluded}


def verify_learner_stub_unsolved(solution_files: list[str]) -> tuple[dict[str, str], bool, int]:
    stub_state: dict[str, str] = {}
    for rel in solution_files:
        stub_state[rel] = (EXERCISE_DIR / rel).read_text(encoding="utf-8").strip()
    stub_unmodified = "can_attack" not in stub_state.get("queen_attack.c", "")

    with tempfile.TemporaryDirectory(prefix="r48_t008_stub_") as tmp:
        scratch_dir = Path(tmp) / "queen-attack"
        shutil.copytree(EXERCISE_DIR, scratch_dir, symlinks=True)
        stub_res = run_cmd(["make", "test"], scratch_dir)

    learner_stub_unsolved = stub_unmodified and (stub_res.returncode != 0)
    assert learner_stub_unsolved, (
        "Learner stub queen_attack.c appears modified/solved "
        f"(unmodified={stub_unmodified}, rc={stub_res.returncode})"
    )
    return stub_state, learner_stub_unsolved, stub_res.returncode


def run_reference_tests(resolved_paths: dict[str, list[str]]) -> dict[str, object]:
    solution_files = resolved_paths["solution"]
    example_files = resolved_paths["example"]
    test_files = resolved_paths["test"]

    with tempfile.TemporaryDirectory(prefix="r48_t008_test_") as tmp:
        scratch_dir = Path(tmp) / "queen-attack"
        shutil.copytree(EXERCISE_DIR, scratch_dir, symlinks=True)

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


def main() -> int:
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    mod = load_course_check()
    config_check = mod.run_config_checks()
    resolved = config_check["resolved_paths"]

    toml_summary = verify_tests_toml()
    stub_state, learner_stub_unsolved, stub_rc = verify_learner_stub_unsolved(resolved["solution"])
    test_run = run_reference_tests(resolved)

    # 8 included canonical cases + 5 C-specific INVALID_POSITION tests = 13
    assert test_run["tests_executed"] >= toml_summary["included_count"], (
        f"Executed tests ({test_run['tests_executed']}) < included count ({toml_summary['included_count']})"
    )

    all_fixtures_rejected = all(
        f["rejected_as_expected"] for f in config_check["negative_fixtures"]
    )
    assert all_fixtures_rejected and len(config_check["negative_fixtures"]) == 3

    evidence = {
        "task": "R48-T008",
        "exercise": "exercises/practice/queen-attack",
        "tool_versions": get_tool_versions(),
        "inputs": {
            "resolved_files": resolved,
            "tests_toml": toml_summary,
            "maintenance_doc": "docs/maintenance/queen-attack.md",
            "config_checker": "tools/course_checks/r48-t008.py",
        },
        "expected": {
            "real_config_valid": True,
            "invalid_fixtures_rejected": 3,
            "tests_executed": 13,
            "failures": 0,
            "ignored": 0,
            "child_exit_code": 0,
            "learner_stub_unsolved": True,
        },
        "actual": {
            "real_config_valid": config_check["real_config_valid"],
            "negative_fixtures": config_check["negative_fixtures"],
            "all_fixtures_rejected": all_fixtures_rejected,
            "tests_executed": test_run["tests_executed"],
            "failures": test_run["failures"],
            "ignored": test_run["ignored"],
            "child_exit_code": test_run["returncode"],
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
        f"PASS: config valid + 3/3 invalid fixtures rejected; stub check exited {stub_rc}; "
        f"{test_run['tests_executed']} tests executed ({test_run['failures']} failures, "
        f"{test_run['ignored']} ignored)."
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
