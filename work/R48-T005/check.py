#!/usr/bin/env python3
"""Verification and complexity measurement script for R48-T005 (saddle-points)."""

from __future__ import annotations

import json
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
EXERCISE_DIR = REPO_ROOT / "exercises" / "practice" / "saddle-points"
WORK_DIR = REPO_ROOT / "work" / "R48-T005"

BENCHMARK_SIZES = [1000, 2000, 4000]
REPETITIONS = 7

BENCHMARK_C_SOURCE = r"""
#define _POSIX_C_SOURCE 199309L
#include "saddle_points.h"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

static double elapsed_us(struct timespec start, struct timespec end)
{
   double sec = (double)(end.tv_sec - start.tv_sec);
   double nsec = (double)(end.tv_nsec - start.tv_nsec);
   return sec * 1e6 + nsec / 1e3;
}

int main(int argc, char **argv)
{
   if (argc != 3) {
      fprintf(stderr, "Usage: %s <columns> <repetitions>\n", argv[0]);
      return 2;
   }

   size_t cols = (size_t)strtoull(argv[1], NULL, 10);
   int reps = atoi(argv[2]);
   assert(cols > 0 && reps > 0);

   /* Single-row all-equal matrix: every cell is a saddle point, so
    * is_greatest_in_row performs the full `cols` comparisons per cell
    * (cols^2 comparisons total per call to saddle_points).
    */
   uint8_t (*matrix)[cols] = malloc(sizeof(uint8_t[1][cols]));
   assert(matrix != NULL);
   memset(matrix, 5, cols);

   /* Assert correctness before timing */
   saddle_points_t *check = saddle_points(1, cols, matrix);
   assert(check != NULL);
   assert(check->count == cols);
   for (size_t i = 0; i < cols; ++i) {
      assert(check->points[i].row == 1);
      assert(check->points[i].column == i + 1);
   }
   free_saddle_points(check);

   for (int r = 0; r < reps; ++r) {
      struct timespec t0, t1;
      clock_gettime(CLOCK_MONOTONIC, &t0);
      saddle_points_t *res = saddle_points(1, cols, matrix);
      clock_gettime(CLOCK_MONOTONIC, &t1);
      assert(res != NULL && res->count == cols);
      free_saddle_points(res);
      printf("%.3f\n", elapsed_us(t0, t1));
   }

   free(matrix);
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
    assert total == 9, f"Expected 9 canonical cases, got {total}"
    assert included == 9, f"Expected 9 included cases, got {included}"
    return {"total_cases": total, "included_count": included, "excluded_count": total - included}


def verify_learner_stub_unsolved(solution_files: list[str]) -> dict[str, str]:
    stub_state: dict[str, str] = {}
    for rel in solution_files:
        stub_state[rel] = (EXERCISE_DIR / rel).read_text(encoding="utf-8").strip()
    assert "is_greatest_in_row" not in stub_state.get("saddle_points.c", ""), (
        "Learner stub saddle_points.c appears modified/solved"
    )
    return stub_state


def run_unit_tests(config: dict[str, object]) -> dict[str, object]:
    files = config["files"]
    solution_files: list[str] = files["solution"]
    example_files: list[str] = files["example"]
    test_files: list[str] = files["test"]

    assert len(solution_files) == len(example_files), (
        f"Solution/example file count mismatch: {solution_files} vs {example_files}"
    )

    with tempfile.TemporaryDirectory(prefix="r48_t005_test_") as tmp:
        scratch_dir = Path(tmp) / "saddle-points"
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
            "returncode": res.returncode,
            "tests_executed": total_tests,
            "failures": failures,
            "ignored": ignored,
            "stdout": res.stdout,
            "stderr": res.stderr,
        }


def run_complexity_measurements(config: dict[str, object]) -> list[dict[str, object]]:
    files = config["files"]
    solution_files: list[str] = files["solution"]
    example_files: list[str] = files["example"]

    with tempfile.TemporaryDirectory(prefix="r48_t005_bench_") as tmp:
        scratch_dir = Path(tmp) / "saddle-points"
        shutil.copytree(EXERCISE_DIR, scratch_dir, symlinks=True)

        for ex_rel, sol_rel in zip(example_files, solution_files):
            shutil.copy2(scratch_dir / ex_rel, scratch_dir / sol_rel)

        bench_c = scratch_dir / "bench.c"
        bench_c.write_text(BENCHMARK_C_SOURCE, encoding="utf-8")

        compile_res = run_cmd(
            [
                "cc",
                "-std=c99",
                "-O2",
                "-Wall",
                "-Wextra",
                "-Werror",
                "-pedantic",
                "saddle_points.c",
                "bench.c",
                "-o",
                "bench.out",
            ],
            scratch_dir,
        )
        assert compile_res.returncode == 0, (
            f"Benchmark compile failed:\n{compile_res.stdout}\n{compile_res.stderr}"
        )

        measurements: list[dict[str, object]] = []
        for cols in BENCHMARK_SIZES:
            run_res = run_cmd(["./bench.out", str(cols), str(REPETITIONS)], scratch_dir)
            assert run_res.returncode == 0, (
                f"Benchmark failed for cols={cols}:\n{run_res.stdout}\n{run_res.stderr}"
            )
            samples_us = [float(line) for line in run_res.stdout.strip().splitlines() if line.strip()]
            assert len(samples_us) == REPETITIONS, (
                f"Expected {REPETITIONS} samples, got {len(samples_us)}"
            )
            measurements.append(
                {
                    "rows": 1,
                    "columns": cols,
                    "repetitions": REPETITIONS,
                    "row_scan_comparisons": cols * cols,
                    "samples_us": samples_us,
                    "median_us": round(statistics.median(samples_us), 3),
                }
            )
        return measurements


def main() -> int:
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    config = json.loads((EXERCISE_DIR / ".meta" / "config.json").read_text(encoding="utf-8"))

    toml_summary = verify_tests_toml()
    stub_state = verify_learner_stub_unsolved(config["files"]["solution"])
    test_run = run_unit_tests(config)

    assert test_run["tests_executed"] == toml_summary["included_count"], (
        f"Executed tests ({test_run['tests_executed']}) != included count ({toml_summary['included_count']})"
    )

    measurements = run_complexity_measurements(config)

    evidence = {
        "task": "R48-T005",
        "exercise": "exercises/practice/saddle-points",
        "tool_versions": get_tool_versions(),
        "inputs": {
            "config_files": config["files"],
            "tests_toml": toml_summary,
            "benchmark_matrix_shape": "1 x columns (all elements = 5)",
            "benchmark_columns": BENCHMARK_SIZES,
            "repetitions": REPETITIONS,
        },
        "expected": {
            "tests_executed": 9,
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
            "stub_files": stub_state,
            "measurements": measurements,
        },
    }

    (WORK_DIR / "evidence.json").write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    (WORK_DIR / "make_test_output.txt").write_text(
        test_run["stdout"] + ("\n" + test_run["stderr"] if test_run["stderr"] else ""),
        encoding="utf-8",
    )
    summary_str = ", ".join(f"1x{m['columns']}={m['median_us']}us" for m in measurements)
    print(
        f"PASS: {test_run['tests_executed']} tests executed (0 failures, 0 ignored); "
        f"medians ({REPETITIONS} reps): {summary_str}."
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
