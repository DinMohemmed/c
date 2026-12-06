#!/usr/bin/env python3
"""Path and configuration validator for exercises/practice/queen-attack (R48-T008)."""

from __future__ import annotations

import json
import shutil
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
EXERCISE_DIR = REPO_ROOT / "exercises" / "practice" / "queen-attack"

REQUIRED_ROLES = ("solution", "test", "example")
OPTIONAL_ROLES = ("editor",)


class ConfigValidationError(ValueError):
    """Raised when an exercise config.json files entry is missing or invalid."""

    def __init__(self, reason: str, detail: str) -> None:
        self.reason = reason
        super().__init__(f"[{reason}] {detail}")


def resolve_within_exercise(exercise_root: Path, rel_path: str, role: str) -> Path:
    """Resolve a declared relative path inside exercise_root, rejecting traversal."""
    if not isinstance(rel_path, str) or not rel_path.strip():
        raise ConfigValidationError("invalid-path", f"{role} contains empty or non-string path")

    candidate = Path(rel_path)
    if candidate.is_absolute():
        raise ConfigValidationError("outside-exercise", f"{role} path {rel_path!r} must be relative")
    if ".." in candidate.parts:
        raise ConfigValidationError("outside-exercise", f"{role} path {rel_path!r} uses parent traversal")

    root_resolved = exercise_root.resolve()
    resolved = (exercise_root / candidate).resolve()
    if not resolved.is_relative_to(root_resolved):
        raise ConfigValidationError("outside-exercise", f"{role} path {rel_path!r} escapes exercise directory")
    if not resolved.is_file():
        raise ConfigValidationError(f"missing-{role}", f"{role} file does not exist: {rel_path!r}")
    return resolved


def validate_config_paths(exercise_root: Path, config_data: dict[str, object]) -> dict[str, list[str]]:
    """Parse and validate config['files'] entries strictly within exercise_root."""
    files = config_data.get("files")
    if not isinstance(files, dict):
        raise ConfigValidationError("missing-files-object", "config.json missing 'files' object")

    resolved_map: dict[str, list[str]] = {}
    for role in REQUIRED_ROLES:
        entries = files.get(role)
        if not isinstance(entries, list) or len(entries) == 0:
            raise ConfigValidationError(f"missing-{role}", f"config.json 'files.{role}' must be non-empty")
        resolved_map[role] = [
            str(resolve_within_exercise(exercise_root, item, role).relative_to(exercise_root.resolve()))
            for item in entries
        ]

    for role in OPTIONAL_ROLES:
        if role in files:
            entries = files[role]
            if not isinstance(entries, list):
                raise ConfigValidationError(f"invalid-{role}", f"config.json 'files.{role}' must be a list")
            resolved_map[role] = [
                str(resolve_within_exercise(exercise_root, item, role).relative_to(exercise_root.resolve()))
                for item in entries
            ]
        else:
            resolved_map[role] = []

    return resolved_map


def run_negative_fixtures(real_config: dict[str, object]) -> list[dict[str, object]]:
    """Verify missing-reference, missing-test, and outside-exercise fixtures all fail as intended."""
    fixtures = [
        ("missing-reference", "example", [".meta/missing_example.c"], "missing-example"),
        ("missing-test", "test", ["test_missing_queen_attack.c"], "missing-test"),
        ("outside-exercise", "solution", ["../outside_queen_attack.c", "queen_attack.h"], "outside-exercise"),
    ]
    results: list[dict[str, object]] = []

    with tempfile.TemporaryDirectory(prefix="r48_t008_fixtures_") as tmp:
        scratch = Path(tmp) / "queen-attack"
        shutil.copytree(EXERCISE_DIR, scratch, symlinks=True)

        for name, role, bad_paths, expected_reason in fixtures:
            mutated = json.loads(json.dumps(real_config))
            mutated["files"][role] = bad_paths
            rejected = False
            actual_reason = None
            detail = None
            try:
                validate_config_paths(scratch, mutated)
            except ConfigValidationError as exc:
                rejected = exc.reason == expected_reason
                actual_reason = exc.reason
                detail = str(exc)
            assert rejected, (
                f"Fixture {name} failed to trigger {expected_reason!r}: "
                f"got reason={actual_reason!r}, detail={detail!r}"
            )
            results.append(
                {
                    "fixture": name,
                    "role": role,
                    "paths": bad_paths,
                    "expected_reason": expected_reason,
                    "actual_reason": actual_reason,
                    "rejected_as_expected": rejected,
                }
            )

    return results


def run_config_checks() -> dict[str, object]:
    """Validate real queen-attack/.meta/config.json and negative fixtures."""
    config_path = EXERCISE_DIR / ".meta" / "config.json"
    config_data = json.loads(config_path.read_text(encoding="utf-8"))
    resolved = validate_config_paths(EXERCISE_DIR, config_data)
    fixtures = run_negative_fixtures(config_data)
    return {
        "config_path": str(config_path.relative_to(REPO_ROOT)),
        "resolved_paths": resolved,
        "real_config_valid": True,
        "negative_fixtures": fixtures,
    }


def main() -> int:
    result = run_config_checks()
    print(
        f"PASS: real config.json valid ({len(result['resolved_paths']['solution'])} solution, "
        f"{len(result['resolved_paths']['test'])} test, "
        f"{len(result['resolved_paths']['example'])} example); "
        f"{len(result['negative_fixtures'])}/3 invalid fixtures rejected."
    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (AssertionError, ConfigValidationError, FileNotFoundError, json.JSONDecodeError) as exc:
        print(f"CHECK FAILED: {exc}", file=sys.stderr)
        raise SystemExit(1)
