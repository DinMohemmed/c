#!/usr/bin/env python3
"""Verification script for R48-T003 (palindrome-products mutation-driven regression)."""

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
EXERCISE_DIR = REPO_ROOT / "exercises" / "practice" / "palindrome-products"
WORK_DIR = REPO_ROOT / "work" / "R48-T003"

REJECTING_UUID = "5cff78fe-cf02-459d-85c2-ce584679f887"
REJECTING_TEST = "test_smallest_palindrome_from_single_digit_factors"

MUTANT_TARGET = (
    "   return (n == tail)          /* even length */\n"
    "          || (n == tail / 10); /* odd length - discard the middle */"
)
MUTANT_REPLACEMENT = "   return (n == tail);"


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


def verify_tests_toml() -> dict[str, object]:
    toml_path = EXERCISE_DIR / ".meta" / "tests.toml"
    with toml_path.open("rb") as f:
        data = tomllib.load(f)

    total = len(data)
    included = [k for k, v in data.items() if v.get("include", True) is not False]
    assert total == 13, f"Expected 13 canonical cases, got {total}"
    assert len(included) == 13, f"Expected 13 included cases, got {len(included)}"
    assert REJECTING_UUID in data, f"Missing rejecting UUID {REJECTING_UUID}"
    return {
        "total_cases": total,
        "included_count": len(included),
        "excluded_count": total - len(included),
        "rejecting_uuid": REJECTING_UUID,
        "rejecting_description": data[REJECTING_UUID]["description"],
    }


def verify_learner_stub_unsolved(solution_files: list[str]) -> tuple[dict[str, str], bool, int]:
    stub_state: dict[str, str] = {}
    for rel in solution_files:
        stub_state[rel] = (EXERCISE_DIR / rel).read_text(encoding="utf-8").strip()
    stub_unmodified = "get_palindrome_product" not in stub_state.get("palindrome_products.c", "")

    with tempfile.TemporaryDirectory(prefix="r48_t003_stub_") as tmp:
        scratch_dir = Path(tmp) / "palindrome-products"
        shutil.copytree(EXERCISE_DIR, scratch_dir, symlinks=True)
        stub_res = run_cmd(["make", "test"], scratch_dir)

    learner_stub_unsolved = stub_unmodified and (stub_res.returncode != 0)
    assert learner_stub_unsolved, (
        "Learner stub palindrome_products.c appears modified/solved "
        f"(unmodified={stub_unmodified}, rc={stub_res.returncode})"
    )
    return stub_state, learner_stub_unsolved, stub_res.returncode


def run_in_scratch(config: dict[str, object], mutate: bool) -> dict[str, object]:
    files = config["files"]
    solution_files: list[str] = files["solution"]
    example_files: list[str] = files["example"]
    test_files: list[str] = files["test"]

    assert len(solution_files) == len(example_files), (
        f"Solution/example file count mismatch: {solution_files} vs {example_files}"
    )

    with tempfile.TemporaryDirectory(prefix="r48_t003_") as tmp:
        scratch_dir = Path(tmp) / "palindrome-products"
        shutil.copytree(EXERCISE_DIR, scratch_dir, symlinks=True)

        for ex_rel, sol_rel in zip(example_files, solution_files):
            shutil.copy2(scratch_dir / ex_rel, scratch_dir / sol_rel)

        if mutate:
            sol_c = scratch_dir / "palindrome_products.c"
            src = sol_c.read_text(encoding="utf-8")
            assert MUTANT_TARGET in src, "Expected target snippet not found in reference C file"
            sol_c.write_text(src.replace(MUTANT_TARGET, MUTANT_REPLACEMENT, 1), encoding="utf-8")

        for test_rel in test_files:
            test_path = scratch_dir / test_rel
            src = test_path.read_text(encoding="utf-8")
            updated = re.sub(r"^\s*TEST_IGNORE\(\);[^\n]*\n", "", src, flags=re.MULTILINE)
            test_path.write_text(updated, encoding="utf-8")

        res = run_cmd(["make", "test"], scratch_dir)
        combined = (res.stdout + "\n" + res.stderr).strip()

        match = re.search(r"(\d+)\s+Tests\s+(\d+)\s+Failures\s+(\d+)\s+Ignored", combined)
        assert match is not None, f"Could not parse Unity summary from output:\n{combined}"

        total_tests = int(match.group(1))
        failures = int(match.group(2))
        ignored = int(match.group(3))

        assert total_tests > 0, "Zero-test run detected"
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
    stub_state, learner_stub_unsolved, stub_rc = verify_learner_stub_unsolved(
        config["files"]["solution"]
    )

    original = run_in_scratch(config, mutate=False)
    assert original["returncode"] == 0, (
        f"Original reference failed make test (exit {original['returncode']})"
    )
    assert original["failures"] == 0, f"Original reference had {original['failures']} failures"
    assert original["tests_executed"] == toml_summary["included_count"], (
        f"Executed tests ({original['tests_executed']}) != included count ({toml_summary['included_count']})"
    )

    mutant = run_in_scratch(config, mutate=True)
    assert mutant["returncode"] != 0, "Mutated reference unexpectedly exited 0"
    assert mutant["failures"] > 0, "Mutated reference unexpectedly had 0 failures"
    rejecting_test_failed = bool(
        re.search(rf"^.*:{re.escape(REJECTING_TEST)}:.*FAIL", mutant["stdout"], re.MULTILINE)
    )
    assert rejecting_test_failed, (
        f"Named rejecting test {REJECTING_TEST} did not fail under mutant"
    )

    evidence = {
        "task": "R48-T003",
        "exercise": "exercises/practice/palindrome-products",
        "tool_versions": get_tool_versions(),
        "inputs": {
            "config_files": config["files"],
            "tests_toml": toml_summary,
            "mutant": {
                "target": MUTANT_TARGET,
                "replacement": MUTANT_REPLACEMENT,
                "rejecting_uuid": REJECTING_UUID,
                "rejecting_test": REJECTING_TEST,
                "smallest_diagnostic_input": {"from": 1, "to": 9},
            },
        },
        "expected": {
            "original": {"returncode": 0, "tests_executed": 13, "failures": 0, "ignored": 0},
            "mutant": {"returncode_nonzero": True, "rejecting_test_fails": REJECTING_TEST},
            "learner_stub_unsolved": True,
        },
        "actual": {
            "original": {
                "returncode": original["returncode"],
                "tests_executed": original["tests_executed"],
                "failures": original["failures"],
                "ignored": original["ignored"],
            },
            "mutant": {
                "returncode": mutant["returncode"],
                "tests_executed": mutant["tests_executed"],
                "failures": mutant["failures"],
                "ignored": mutant["ignored"],
                "rejecting_test_failed": rejecting_test_failed,
            },
            "learner_stub_unsolved": learner_stub_unsolved,
            "unchanged_stub_make_test_returncode": stub_rc,
            "stub_files": stub_state,
        },
    }

    (WORK_DIR / "evidence.json").write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    (WORK_DIR / "original_test_output.txt").write_text(
        original["stdout"] + ("\n" + original["stderr"] if original["stderr"] else ""),
        encoding="utf-8",
    )
    (WORK_DIR / "mutant_test_output.txt").write_text(
        mutant["stdout"] + ("\n" + mutant["stderr"] if mutant["stderr"] else ""),
        encoding="utf-8",
    )

    print(
        f"PASS: original={original['tests_executed']} tests (0 failures); "
        f"mutant={mutant['tests_executed']} tests ({mutant['failures']} failures, "
        f"rejected by {REJECTING_TEST})."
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
