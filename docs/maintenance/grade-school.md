# Maintenance Guide: `grade-school`

## Canonical Test Exclusion Review (R48-T001)

`exercises/practice/grade-school/.meta/tests.toml` contains **23** canonical test entries:
- **Before:** 20 included, 3 excluded (`include = false`)
- **After:** 20 included, 3 excluded (`include = false`) — 0 inclusion changes

All 3 exclusions are **superseded replacement cases** from `problem-specifications` (not unsupported C behavior). Both `include = false` entries and their active replacements remain verified against `.meta/example.c`.

### Excluded UUID Mapping

| Excluded UUID | Description | Exclusion Reason | Replacing UUID & Test Function (`test_grade_school.c`) | C Operation Involved (`.meta/example.c`) |
|---|---|---|---|---|
| `c125dab7-2a53-492f-a99a-56ad511940d8` | `"A student can't be in two different grades"` | Replacement case (superseded in `problem-specifications` by two split cases) | `d7982c4f-1602-49f6-a651-620f2614243a` (`test_student_not_added_to_same_grade_in_roster_more_than_once`) and `c7ec1c5e-9ab7-4d3b-be5c-29f2f7a237c5` (`test_student_not_added_to_multiple_grades_in_roster`), via intermediate `a0c7b9b8` and `6a03b61e` | `add_student()` calls `student_is_on_roster(roster, name)` using `strncmp(..., MAX_NAME_LENGTH)` across all grades and returns `false` if already present |
| `a0c7b9b8-0e89-47f8-8b4a-c50f885e79d1` | `"A student can only be added to the same grade in the roster once"` | Replacement case (reimplements `c125dab7`, itself reimplemented) | `d7982c4f-1602-49f6-a651-620f2614243a` (`test_student_not_added_to_same_grade_in_roster_more_than_once`) | `add_student()` checks `student_is_on_roster(roster, name)` and rejects adding duplicate `"James"` to grade 2 |
| `6a03b61e-1211-4783-a3cc-fc7f773fba3f` | `"A student cannot be added to more than one grade in the sorted roster"` | Replacement case (reimplements `c125dab7`, itself reimplemented) | `c7ec1c5e-9ab7-4d3b-be5c-29f2f7a237c5` (`test_student_not_added_to_multiple_grades_in_roster`) | `add_student()` checks `student_is_on_roster(roster, name)` across the entire roster and rejects `"James"` in grade 3 after grade 2 |

### Verification Command

```bash
python3 work/R48-T001/check.py
```
