# Maintenance Guide: `wordy`

## Overview

`exercises/practice/wordy` does **not** use a per-exercise Jinja2 template (`.meta/template.j2`), so `bin/generate_tests` does not generate `test_wordy.c`. Instead:

- **Generated / synced metadata:** `exercises/practice/wordy/.meta/tests.toml` is generated and updated by `bin/configlet sync --tests`.
- **Hand-maintained files:**
  - `exercises/practice/wordy/test_wordy.c` (Unity C test suite)
  - `exercises/practice/wordy/.meta/example.c` and `.meta/example.h` (maintained reference solution)
  - `exercises/practice/wordy/wordy.c` and `wordy.h` (learner stub — kept unsolved)
  - `exercises/practice/wordy/makefile` and `.docs/instructions.md`

## Exact Generation Command

Fetch `configlet` if not already present:

```bash
./bin/fetch-configlet
```

Sync / regenerate `exercises/practice/wordy/.meta/tests.toml` from `problem-specifications`:

```bash
./bin/configlet sync --tests exclude --exercise wordy --update --yes
```

For offline regeneration using the cached `problem-specifications` repository (`~/.cache/exercism/configlet/problem-specifications`) in a temporary track copy `<tmp_dir>`:

```bash
./bin/configlet sync -t <tmp_dir> --tests exclude --exercise wordy --update --yes --offline
```

To run the maintained reference implementation against all 23 tests (in a temporary copy, without modifying the learner stub):

```bash
python3 work/R48-T002/check.py
```

## Input Files

1. `~/.cache/exercism/configlet/problem-specifications/exercises/wordy/canonical-data.json` — upstream canonical test cases (UUIDs, descriptions, inputs, expected results).
2. `exercises/practice/wordy/.meta/tests.toml` — track-level test inclusion/exclusion list; header notes:
   > `# This is an auto-generated file. Regular comments will be removed when this file is regenerated. Regenerating will not touch any manually added keys, so comments can be added in a "comment" key.`
3. `exercises/practice/wordy/.meta/config.json` — maps `solution` (`wordy.c`, `wordy.h`), `test` (`test_wordy.c`), and `example` (`.meta/example.c`, `.meta/example.h`).
4. `exercises/practice/wordy/.docs/instructions.md` — problem specification.

> **Note:** Upstream `problem-specifications` also contains 4 newer cases (`18983214-1dfc-4ebd-ac77-c110dde699ce`, `607c08ee-2241-4288-916d-dae5455c87e6`, `bb9f2082-171c-46ad-ad4e-c3f72087c1b5`, `6fa05f17-405a-4742-80ae-5d1a8edb0d5d`) not yet present in `tests.toml` or `test_wordy.c`. Running `configlet sync --tests exclude` preserves all 23 existing cases and marks those 4 as `include = false`.

## Case-to-Output Mapping (`tests.toml` → `test_wordy.c`)

All 23 canonical cases in `exercises/practice/wordy/.meta/tests.toml` map 1-to-1 to `test_wordy.c`:

| # | UUID (`tests.toml`) | Description | Unity Test Function (`test_wordy.c`) |
|---|---|---|---|
| 1 | `88bf4b28-0de3-4883-93c7-db1b14aa806e` | `just a number` | `test_just_a_number` |
| 2 | `bb8c655c-cf42-4dfc-90e0-152fcfd8d4e0` | `addition` | `test_addition` |
| 3 | `79e49e06-c5ae-40aa-a352-7a3a01f70015` | `more addition` | `test_more_addition` |
| 4 | `b345dbe0-f733-44e1-863c-5ae3568f3803` | `addition with negative numbers` | `test_addition_with_negative_numbers` |
| 5 | `cd070f39-c4cc-45c4-97fb-1be5e5846f87` | `large addition` | `test_large_addition` |
| 6 | `0d86474a-cd93-4649-a4fa-f6109a011191` | `subtraction` | `test_subtraction` |
| 7 | `30bc8395-5500-4712-a0cf-1d788a529be5` | `multiplication` | `test_multiplication` |
| 8 | `34c36b08-8605-4217-bb57-9a01472c427f` | `division` | `test_division` |
| 9 | `da6d2ce4-fb94-4d26-8f5f-b078adad0596` | `multiple additions` | `test_multiple_additions` |
| 10 | `7fd74c50-9911-4597-be09-8de7f2fea2bb` | `addition and subtraction` | `test_addition_and_subtraction` |
| 11 | `b120ffd5-bad6-4e22-81c8-5512e8faf905` | `multiple subtraction` | `test_multiple_subtraction` |
| 12 | `4f4a5749-ef0c-4f60-841f-abcfaf05d2ae` | `subtraction then addition` | `test_subtraction_then_addition` |
| 13 | `312d908c-f68f-42c9-aa75-961623cc033f` | `multiple multiplication` | `test_multiple_multiplication` |
| 14 | `38e33587-8940-4cc1-bc28-bfd7e3966276` | `addition and multiplication` | `test_addition_and_multiplication` |
| 15 | `3c854f97-9311-46e8-b574-92b60d17d394` | `multiple division` | `test_multiple_division` |
| 16 | `3ad3e433-8af7-41ec-aa9b-97b42ab49357` | `unknown operation` | `test_unknown_operation` |
| 17 | `8a7e85a8-9e7b-4d46-868f-6d759f4648f8` | `Non math question` | `test_non_math_question` |
| 18 | `42d78b5f-dbd7-4cdb-8b30-00f794bb24cf` | `reject problem missing an operand` | `test_reject_problem_missing_an_operand` |
| 19 | `c2c3cbfc-1a72-42f2-b597-246e617e66f5` | `reject problem with no operands or operators` | `test_reject_problem_with_no_operands_or_operators` |
| 20 | `4b3df66d-6ed5-4c95-a0a1-d38891fbdab6` | `reject two operations in a row` | `test_reject_two_operations_in_a_row` |
| 21 | `6abd7a50-75b4-4665-aa33-2030fd08bab1` | `reject two numbers in a row` | `test_reject_two_numbers_in_a_row` |
| 22 | `10a56c22-e0aa-405f-b1d2-c642d9c4c9de` | `reject postfix notation` | `test_reject_postfix_notation` |
| 23 | `0035bc63-ac43-4bb5-ad6d-e8651b7d954e` | `reject prefix notation` | `test_reject_prefix_notation` |
