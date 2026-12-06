# Maintenance Guide: `queen-attack`

## File-Role Map & Configuration Verification (R48-T008)

All exercise paths are declared explicitly in `exercises/practice/queen-attack/.meta/config.json` under the `files` object and resolve strictly inside `exercises/practice/queen-attack/`:

| Role | Declared Path(s) (`config.json`) | Source Type | Purpose |
|---|---|---|---|
| **Learner stub** (`files.solution`) | `queen_attack.c`, `queen_attack.h` | Hand-maintained | Minimal stub and public `can_attack` / `position_t` / `attack_status_t` interface (kept unsolved in repo) |
| **Test suite** (`files.test`) | `test_queen_attack.c` | Hand-maintained | Unity test suite (13 `RUN_TEST` cases: 5 C-specific `INVALID_POSITION`/bounds tests + 8 included canonical cases) |
| **Reference solution** (`files.example`) | `.meta/example.c` | Hand-maintained | Maintained C reference implementation (shares `queen_attack.h` with the stub) |
| **Editor files** (`files.editor`) | *(omitted in `config.json`)* | Optional | Checked when present; not required when omitted (`configlet sync --filepaths` passes) |
| **Canonical inclusion manifest** | `.meta/tests.toml` | Generated / synced (`configlet sync --tests`) | 13 canonical entries (8 included, 5 excluded `Create` cases; manual `comment` keys preserved) |
| **Exercise config & docs** | `.meta/config.json`, `.docs/instructions.md` | Hand-maintained | Exercise metadata, file mapping, and problem specification |
| **Build & test runner** | `makefile`, `test-framework/unity.{c,h}` | Hand-maintained | Exercise Makefile and bundled Unity harness |
| **Build artifacts** | `tests.out`, `memcheck.out`, `*.o`, `build/exercises/practice/queen-attack/` | Generated at build/test time | Compiled test binaries and staging directory (gitignored) |

## How the Runner Discovers `.meta/tests.toml` and `.meta/example.c`

1. **Track Makefile (`makefile` at repo root):** Maps the exercise slug `queen-attack` (and underscore form `queen_attack`) to `exercises/practice/queen-attack/.meta/example.c`, `queen_attack.h`, `test_queen_attack.c`, `makefile`, and `test-framework/`, copying them into `build/exercises/practice/queen-attack/`, stripping `TEST_IGNORE();`, and running `tests.out` + `memcheck`.
2. **Track Configlet & Tooling (`bin/configlet`, `tools/course_checks/r48-t008.py`):** Resolves `exercises/practice/queen-attack/.meta/tests.toml` and parses `.meta/config.json`'s `files` object directly (rejecting absolute paths, `..` parent traversal, paths escaping the exercise root, and missing files).

## Reproducible Validation Commands

```bash
python3 tools/course_checks/r48-t008.py
python3 work/R48-T008/check.py
```
