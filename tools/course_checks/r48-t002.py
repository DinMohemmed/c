#!/usr/bin/env python3
"""Reusable regeneration and reference-test check for exercises/practice/wordy (R48-T002)."""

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
EXERCISE_REL = Path("exercises/practice/wordy")
EXERCISE_DIR = REPO_ROOT / EXERCISE_REL

TIMESTAMP_RE = re.compile(r"^#.*(?:generated|timestamp|date).*$", re.IGNORECASE | re.MULTILINE)


def run_cmd(cmd: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    """Run a subprocess command and capture stdout/stderr without raising."""
    return subprocess.run(cmd, cwd=cwd, text=True, capture_output=True, check=False)


def find_configlet() -> Path:
    """Return the path to configlet (preferring ./bin/configlet)."""
    local = REPO_ROOT / "bin" / "configlet"
    if local.exists():
        return local
    found = shutil.which("configlet")
    if found:
        return Path(found)
    raise FileNotFoundError("configlet not found; run ./bin/fetch-configlet first")


def normalize_toml_text(text: str) -> str:
    """Strip documented timestamp comment lines if present before comparing."""
    return TIMESTAMP_RE.sub("# <normalized-timestamp>", text)


def regenerate_once(configlet: Path, tmp_root: Path, label: str) -> tuple[str, dict[str, object]]:
    """Copy minimal track files to a fresh temp dir and run configlet sync offline."""
    track_copy = tmp_root / label
    track_copy.mkdir(parents=True, exist_ok=True)
    shutil.copy2(REPO_ROOT / "config.json", track_copy / "config.json")
    shutil.copytree(EXERCISE_DIR, track_copy / EXERCISE_REL, symlinks=True)

    cmd = [
        str(configlet),
        "sync",
        "-t",
        str(track_copy),
        "--tests",
        "exclude",
        "--exercise",
        "wordy",
        "--update",
        "--yes",
        "--offline",
    ]
    res = run_cmd(cmd, REPO_ROOT)
    if res.returncode != 0:
        raise RuntimeError(
            f"configlet sync ({label}) failed with exit {res.returncode}:\n{res.stdout}\n{res.stderr}"
        )

    toml_path = track_copy / EXERCISE_REL / ".meta" / "tests.toml"
    raw = toml_path.read_text(encoding="utf-8")
    parsed = tomllib.loads(raw)
    return raw, parsed


def check_two_regenerations() -> dict[str, object]:
    """Regenerate wordy/.meta/tests.toml in two fresh temp copies and compare."""
    configlet = find_configlet()
    source_toml = EXERCISE_DIR / ".meta" / "tests.toml"
    source_data = tomllib.loads(source_toml.read_text(encoding="utf-8"))
    source_uuids = set(source_data.keys())

    with tempfile.TemporaryDirectory(prefix="r48_t002_regen_") as tmp:
        tmp_root = Path(tmp)
        raw_a, data_a = regenerate_once(configlet, tmp_root, "copy_a")
        raw_b, data_b = regenerate_once(configlet, tmp_root, "copy_b")

    norm_a = normalize_toml_text(raw_a)
    norm_b = normalize_toml_text(raw_b)
    assert norm_a == norm_b, "Two configlet sync regenerations produced different tests.toml output"

    regen_uuids = set(data_a.keys())
    missing = source_uuids - regen_uuids
    assert not missing, f"Cases silently dropped during regeneration: {sorted(missing)}"

    return {
        "source_case_count": len(source_uuids),
        "regenerated_case_count": len(regen_uuids),
        "regenerated_included_count": sum(
            1 for v in data_a.values() if isinstance(v, dict) and v.get("include", True) is not False
        ),
        "regenerated_excluded_count": sum(
            1 for v in data_a.values() if isinstance(v, dict) and v.get("include") is False
        ),
        "two_runs_identical": norm_a == norm_b,
        "dropped_uuids": sorted(missing),
    }


def check_learner_stub_unsolved(solution_files: list[str]) -> dict[str, str]:
    """Verify learner stub files in the working tree remain unsolved."""
    stub_state: dict[str, str] = {}
    for rel in solution_files:
        stub_state[rel] = (EXERCISE_DIR / rel).read_text(encoding="utf-8").strip()
    assert "answer(" not in stub_state.get("wordy.c", ""), (
        "Learner stub wordy.c appears modified/solved"
    )
    return stub_state


def check_reference_tests() -> dict[str, object]:
    """Run make test in a scratch copy of wordy with .meta/example.{c,h} substituted."""
    config = json.loads((EXERCISE_DIR / ".meta" / "config.json").read_text(encoding="utf-8"))
    files = config["files"]
    solution_files: list[str] = files["solution"]
    example_files: list[str] = files["example"]
    test_files: list[str] = files["test"]

    assert len(solution_files) == len(example_files), (
        f"Solution/example file count mismatch: {solution_files} vs {example_files}"
    )

    stub_state = check_learner_stub_unsolved(solution_files)

    with tempfile.TemporaryDirectory(prefix="r48_t002_test_") as tmp:
        scratch_dir = Path(tmp) / "wordy"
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

    return {
        "config_files": files,
        "stub_files": stub_state,
        "returncode": res.returncode,
        "tests_executed": total_tests,
        "failures": failures,
        "ignored": ignored,
        "stdout": res.stdout,
        "stderr": res.stderr,
    }


def run_all_checks() -> dict[str, object]:
    """Run both regeneration round-trip and Unity reference test checks."""
    regen = check_two_regenerations()
    tests = check_reference_tests()
    assert tests["tests_executed"] == regen["source_case_count"], (
        f"Executed tests ({tests['tests_executed']}) != tests.toml case count ({regen['source_case_count']})"
    )
    return {"regeneration": regen, "reference_tests": tests}


def main() -> int:
    result = run_all_checks()
    regen = result["regeneration"]
    tests = result["reference_tests"]
    print(
        f"PASS: two-run regeneration identical ({regen['source_case_count']} source cases, "
        f"0 dropped); {tests['tests_executed']} tests executed, "
        f"{tests['failures']} failures, {tests['ignored']} ignored."
    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (AssertionError, FileNotFoundError, RuntimeError) as exc:
        print(f"CHECK FAILED: {exc}", file=sys.stderr)
        raise SystemExit(1)
