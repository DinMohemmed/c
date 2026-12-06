#!/usr/bin/env python3
"""Isolated test runner for exercises/practice/complex-numbers (R48-T009)."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
EXERCISE_DIR = REPO_ROOT / "exercises" / "practice" / "complex-numbers"


class RunnerError(RuntimeError):
    """Raised when the isolated test run fails or produces invalid counts."""

    def __init__(self, reason: str, detail: str, result: dict[str, object] | None = None) -> None:
        self.reason = reason
        self.result = result or {}
        super().__init__(f"[{reason}] {detail}")


def load_exercise_config(exercise_dir: Path = EXERCISE_DIR) -> dict[str, object]:
    """Load and return exercises/practice/complex-numbers/.meta/config.json."""
    config_path = exercise_dir / ".meta" / "config.json"
    return json.loads(config_path.read_text(encoding="utf-8"))


def run_isolated_tests(
    exercise_dir: Path = EXERCISE_DIR,
    override_c_source: str | None = None,
    empty_test_selection: bool = False,
) -> dict[str, object]:
    """Run make test in a temporary copy of exercise_dir and propagate failures."""
    config = load_exercise_config(exercise_dir)
    files = config["files"]
    solution_files: list[str] = files["solution"]
    example_files: list[str] = files["example"]
    test_files: list[str] = files["test"]

    scratch_root: Path | None = None
    with tempfile.TemporaryDirectory(prefix="r48_t009_") as tmp:
        scratch_root = Path(tmp)
        scratch_dir = scratch_root / exercise_dir.name
        shutil.copytree(exercise_dir, scratch_dir, symlinks=True)

        if override_c_source is not None:
            c_target = next((s for s in solution_files if Path(s).suffix == ".c"), None)
            if c_target is None:
                raise RunnerError("invalid-config", "No .c solution file in config.json")
            (scratch_dir / c_target).write_text(override_c_source, encoding="utf-8")
        else:
            for ex_rel in example_files:
                ext = Path(ex_rel).suffix
                target_rel = next((s for s in solution_files if Path(s).suffix == ext), None)
                if target_rel is None:
                    raise RunnerError("invalid-config", f"No matching solution file for {ex_rel}")
                shutil.copy2(scratch_dir / ex_rel, scratch_dir / target_rel)

        for test_rel in test_files:
            test_path = scratch_dir / test_rel
            src = test_path.read_text(encoding="utf-8")
            updated = re.sub(r"^\s*TEST_IGNORE\(\);[^\n]*\n", "", src, flags=re.MULTILINE)
            if empty_test_selection:
                updated = re.sub(
                    r"(void tearDown\(void\)\s*\{\s*\}\s*\n)(.*?)(int main\(void\))",
                    r"\1#if 0\n\2#endif\n\3",
                    updated,
                    count=1,
                    flags=re.DOTALL,
                )
                updated = re.sub(
                    r"^\s*RUN_TEST\([^)]*\);\s*\n",
                    "",
                    updated,
                    flags=re.MULTILINE,
                )
            test_path.write_text(updated, encoding="utf-8")

        res = subprocess.run(
            ["make", "test"],
            cwd=scratch_dir,
            text=True,
            capture_output=True,
            check=False,
        )
        combined = (res.stdout + "\n" + res.stderr).strip()
        match = re.search(r"(\d+)\s+Tests\s+(\d+)\s+Failures\s+(\d+)\s+Ignored", combined)
        if match is None:
            raise RunnerError(
                "unparseable-output",
                f"Could not parse Unity summary (rc={res.returncode}):\n{combined}",
                {
                    "returncode": res.returncode,
                    "stdout": res.stdout,
                    "stderr": res.stderr,
                    "scratch_root": str(scratch_root),
                },
            )

        total_tests = int(match.group(1))
        failures = int(match.group(2))
        ignored = int(match.group(3))

        run_info: dict[str, object] = {
            "returncode": res.returncode,
            "tests_executed": total_tests,
            "failures": failures,
            "ignored": ignored,
            "stdout": res.stdout,
            "stderr": res.stderr,
            "scratch_root": str(scratch_root),
        }

        if total_tests == 0:
            raise RunnerError("zero-test-run", "Zero tests were executed", run_info)
        if res.returncode != 0:
            raise RunnerError(
                "nonzero-exit",
                f"make test exited with code {res.returncode} ({failures} failures)",
                run_info,
            )
        if failures != 0 or ignored != 0:
            raise RunnerError(
                "test-assertion-failed",
                f"Unexpected test counts: {failures} failures, {ignored} ignored",
                run_info,
            )

    run_info["temp_dir_cleaned"] = not scratch_root.exists()
    return run_info


def main() -> int:
    info = run_isolated_tests()
    print(
        f"PASS: {info['tests_executed']} tests executed, "
        f"{info['failures']} failures, {info['ignored']} ignored."
    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except RunnerError as exc:
        print(f"RUNNER FAILED: {exc}", file=sys.stderr)
        raise SystemExit(1)
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
