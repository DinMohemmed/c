# Maintenance Guide: `complex-numbers`

## Isolated Test Runner (R48-T009)

`tools/course_checks/r48-t009.py` runs the `exercises/practice/complex-numbers` test suite against `.meta/example.c` inside an isolated temporary directory without modifying the learner stub files (`complex_numbers.c`, `complex_numbers.h`).

### How It Works

1. Reads `exercises/practice/complex-numbers/.meta/config.json` to resolve `files.solution` (`complex_numbers.c`, `complex_numbers.h`), `files.test` (`test_complex_numbers.c`), and `files.example` (`.meta/example.c`).
2. Copies the exercise directory (including dotfiles) into a temporary directory (`tempfile.TemporaryDirectory`), substitutes `.meta/example.c` into `complex_numbers.c` only in that scratch copy, and removes `TEST_IGNORE();` lines in `test_complex_numbers.c`.
3. Executes `make test` via `subprocess.run`, parses Unity's `<N> Tests <F> Failures <I> Ignored` summary, and fails with a non-zero exit code if:
   - `make test` returns a non-zero exit status,
   - `N == 0` (zero-test run), or
   - `F > 0` or `I > 0` (failing or ignored tests).
4. Cleans up the temporary scratch directory automatically on both passing and failing runs, leaving the working tree and learner stub hashes unchanged.

### Prerequisites

- C compiler (`cc` / `clang` / `gcc`, C99) and math library (`-lm`, configured in `exercises/practice/complex-numbers/makefile`)
- GNU `make`
- Bundled Unity test framework (`exercises/practice/complex-numbers/test-framework/`)
- Python 3 (standard library only; `tomllib` requires Python 3.11+)

### Validation Commands

```bash
# Run the isolated runner directly against the reference
python3 tools/course_checks/r48-t009.py

# Run the full R48-T009 verification (real reference, failing mutant, empty test selection, and SHA-256 stub hashes)
python3 work/R48-T009/check.py
```
