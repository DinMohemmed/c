#!/usr/bin/env python3
"""Verification script for R48-T009 (complex-numbers isolated runner)."""

from __future__ import annotations

import hashlib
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
EXERCISE_DIR = REPO_ROOT / "exercises" / "practice" / "complex-numbers"
WORK_DIR = REPO_ROOT / "work" / "R48-T009"
MODULE_PATH = REPO_ROOT / "tools" / "course_checks" / "r48-t009.py"

NAMED_UUID = "9a2c8de9-f068-4f6f-b41c-82232cc6c33e"
NAMED_TEST = "test_add_purely_real_numbers"


def load_runner_module():
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location("r48_t009", MODULE_PATH)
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


def hash_exercise_files(rel_paths: list[str]) -> dict[str, str]:
    hashes: dict[str, str] = {}
    for rel in rel_paths:
        data = (EXERCISE_DIR / rel).read_bytes()
        hashes[rel] = hashlib.sha256(data).hexdigest()
    return hashes


def verify_tests_toml() -> dict[str, object]:
    toml_path = EXERCISE_DIR / ".meta" / "tests.toml"
    with toml_path.open("rb") as f:
        data = tomllib.load(f)
    total = len(data)
    included = sum(1 for v in data.values() if v.get("include", True) is not False)
    assert total == 40, f"Expected 40 canonical entries, got {total}"
    assert included == 40, f"Expected 40 included entries, got {included}"
    assert NAMED_UUID in data, f"Missing named UUID {NAMED_UUID}"
    return {
        "total_cases": total,
        "included_count": included,
        "excluded_count": total - included,
        "named_uuid": NAMED_UUID,
        "named_description": data[NAMED_UUID]["description"],
    }


def verify_learner_stub_unsolved(solution_files: list[str]) -> tuple[dict[str, str], bool, int]:
    stub_state: dict[str, str] = {}
    for rel in solution_files:
        stub_state[rel] = (EXERCISE_DIR / rel).read_text(encoding="utf-8").strip()
    has_todo = "// TODO: implement" in stub_state.get("complex_numbers.c", "")

    with tempfile.TemporaryDirectory(prefix="r48_t009_stub_") as tmp:
        scratch_dir = Path(tmp) / "complex-numbers"
        shutil.copytree(EXERCISE_DIR, scratch_dir, symlinks=True)
        stub_res = run_cmd(["make", "test"], scratch_dir)

    learner_stub_unsolved = has_todo and (stub_res.returncode != 0)
    assert learner_stub_unsolved, (
        f"Learner stub appears solved or passed make test (has_todo={has_todo}, rc={stub_res.returncode})"
    )
    return stub_state, learner_stub_unsolved, stub_res.returncode


def main() -> int:
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    mod = load_runner_module()
    config = mod.load_exercise_config()
    solution_files: list[str] = config["files"]["solution"]
    tracked_for_hash = solution_files + config["files"]["test"]

    toml_summary = verify_tests_toml()

    # 1. Stub check + hashing before/after
    hashes_before_stub = hash_exercise_files(tracked_for_hash)
    stub_state, learner_stub_unsolved, stub_rc = verify_learner_stub_unsolved(solution_files)
    hashes_after_stub = hash_exercise_files(tracked_for_hash)
    stub_hashes_unchanged = hashes_before_stub == hashes_after_stub
    assert stub_hashes_unchanged, "Learner file hashes changed during stub check"

    # 2. Direct CLI execution of tools/course_checks/r48-t009.py
    hashes_before_cli = hash_exercise_files(tracked_for_hash)
    cli_res = run_cmd([sys.executable, "-B", str(MODULE_PATH)], REPO_ROOT)
    hashes_after_cli = hash_exercise_files(tracked_for_hash)
    cli_hashes_unchanged = hashes_before_cli == hashes_after_cli
    assert cli_res.returncode == 0, f"CLI runner failed (rc={cli_res.returncode}): {cli_res.stderr}"
    assert cli_hashes_unchanged, "Learner file hashes changed during CLI runner run"

    # 3. Real reference run via runner API
    hashes_before_real = hash_exercise_files(tracked_for_hash)
    real_info = mod.run_isolated_tests()
    hashes_after_real = hash_exercise_files(tracked_for_hash)
    real_hashes_unchanged = hashes_before_real == hashes_after_real
    real_temp_cleaned = bool(real_info["temp_dir_cleaned"])
    named_case_passed = bool(
        re.search(rf"^.*:{re.escape(NAMED_TEST)}:.*PASS", str(real_info["stdout"]), re.MULTILINE)
    )
    assert real_hashes_unchanged, "Learner file hashes changed during real reference run"
    assert real_temp_cleaned, "Temporary directory was not cleaned up after real run"
    assert real_info["tests_executed"] == toml_summary["included_count"], (
        f"Executed tests ({real_info['tests_executed']}) != included count ({toml_summary['included_count']})"
    )
    assert named_case_passed, f"Named case {NAMED_TEST} did not pass"

    # 4. Deliberately failing reference run
    example_src = (EXERCISE_DIR / config["files"]["example"][0]).read_text(encoding="utf-8")
    broken_target = "   result.real = a.real + b.real;"
    broken_replacement = "   result.real = a.real - b.real;"
    assert broken_target in example_src
    broken_src = example_src.replace(broken_target, broken_replacement, 1)

    hashes_before_fail = hash_exercise_files(tracked_for_hash)
    failing_info: dict[str, object] = {}
    failing_reason = None
    try:
        mod.run_isolated_tests(override_c_source=broken_src)
    except mod.RunnerError as exc:
        failing_reason = exc.reason
        failing_info = exc.result
    hashes_after_fail = hash_exercise_files(tracked_for_hash)
    fail_hashes_unchanged = hashes_before_fail == hashes_after_fail
    fail_temp_cleaned = bool(
        failing_info.get("scratch_root") and not Path(str(failing_info["scratch_root"])).exists()
    )
    failing_named_test_failed = bool(
        re.search(
            rf"^.*:{re.escape(NAMED_TEST)}:.*FAIL",
            str(failing_info.get("stdout", "")),
            re.MULTILINE,
        )
    )
    assert failing_reason == "nonzero-exit", f"Expected nonzero-exit, got {failing_reason!r}"
    assert int(failing_info.get("failures", 0)) > 0, "Failing reference reported 0 failures"
    assert failing_named_test_failed, f"Named test {NAMED_TEST} did not fail on broken reference"
    assert fail_temp_cleaned, "Temporary directory was not cleaned up after failing run"
    assert fail_hashes_unchanged, "Learner file hashes changed during failing reference run"

    # 5. Empty test selection (zero-test run)
    hashes_before_zero = hash_exercise_files(tracked_for_hash)
    zero_info: dict[str, object] = {}
    zero_reason = None
    try:
        mod.run_isolated_tests(empty_test_selection=True)
    except mod.RunnerError as exc:
        zero_reason = exc.reason
        zero_info = exc.result
    hashes_after_zero = hash_exercise_files(tracked_for_hash)
    zero_hashes_unchanged = hashes_before_zero == hashes_after_zero
    zero_temp_cleaned = bool(
        zero_info.get("scratch_root") and not Path(str(zero_info["scratch_root"])).exists()
    )
    assert zero_reason == "zero-test-run", f"Expected zero-test-run, got {zero_reason!r}"
    assert int(zero_info.get("tests_executed", -1)) == 0, "Expected 0 executed tests"
    assert zero_temp_cleaned, "Temporary directory was not cleaned up after zero-test run"
    assert zero_hashes_unchanged, "Learner file hashes changed during zero-test run"

    all_hashes_identical = (
        stub_hashes_unchanged
        and cli_hashes_unchanged
        and real_hashes_unchanged
        and fail_hashes_unchanged
        and zero_hashes_unchanged
    )

    evidence = {
        "task": "R48-T009",
        "exercise": "exercises/practice/complex-numbers",
        "tool_versions": get_tool_versions(),
        "inputs": {
            "config_files": config["files"],
            "tests_toml": toml_summary,
            "runner": "tools/course_checks/r48-t009.py",
            "maintenance_doc": "docs/maintenance/complex-numbers.md",
            "failing_mutation": {
                "target": broken_target,
                "replacement": broken_replacement,
                "named_test": NAMED_TEST,
            },
        },
        "expected": {
            "real_reference": {"returncode": 0, "tests_executed": 40, "failures": 0, "ignored": 0},
            "failing_reference": {"reason": "nonzero-exit", "named_test_fails": NAMED_TEST},
            "empty_test_selection": {"reason": "zero-test-run", "tests_executed": 0},
            "learner_stub_unsolved": True,
            "learner_hashes_unchanged": True,
        },
        "actual": {
            "cli_runner_returncode": cli_res.returncode,
            "real_reference": {
                "returncode": real_info["returncode"],
                "tests_executed": real_info["tests_executed"],
                "failures": real_info["failures"],
                "ignored": real_info["ignored"],
                "named_case_passed": named_case_passed,
                "temp_dir_cleaned": real_temp_cleaned,
            },
            "failing_reference": {
                "reason": failing_reason,
                "returncode": failing_info.get("returncode"),
                "tests_executed": failing_info.get("tests_executed"),
                "failures": failing_info.get("failures"),
                "named_test_failed": failing_named_test_failed,
                "temp_dir_cleaned": fail_temp_cleaned,
            },
            "empty_test_selection": {
                "reason": zero_reason,
                "returncode": zero_info.get("returncode"),
                "tests_executed": zero_info.get("tests_executed"),
                "temp_dir_cleaned": zero_temp_cleaned,
            },
            "learner_stub_unsolved": learner_stub_unsolved,
            "unchanged_stub_make_test_returncode": stub_rc,
            "learner_hashes_unchanged": all_hashes_identical,
            "file_hashes_sha256": hashes_after_zero,
            "stub_files": stub_state,
        },
    }

    (WORK_DIR / "evidence.json").write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    (WORK_DIR / "make_test_output.txt").write_text(
        str(real_info["stdout"])
        + ("\n" + str(real_info["stderr"]) if real_info["stderr"] else ""),
        encoding="utf-8",
    )

    print(
        f"PASS: real={real_info['tests_executed']} tests (0 failures, 0 ignored); "
        f"failing={failing_reason} ({failing_info.get('failures')} failures); "
        f"empty={zero_reason} (0 tests); stub rc={stub_rc}; hashes identical."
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
