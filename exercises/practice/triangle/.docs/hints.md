# Hints

## Approach Selection

There are two common ways to represent and validate a `triangle_t` (`a`, `b`, `c`):

1. **Direct unsorted pairwise checks (reference approach):**
   - Check all three triangle inequalities directly (`a < b + c`, `b < a + c`, `c < a + b`) and compare pairs `(a == b)`, `(b == c)`, `(a == c)`.
   - **Trade-off:** Uses `O(1)` extra memory with no reordering, at the cost of checking all three inequality permutations (and potentially re-evaluating validity if `is_scalene` delegates to `is_equilateral` and `is_isosceles`).

2. **Sorted 3-element array (alternative approach):**
   - Copy `{ sides.a, sides.b, sides.c }` into a 3-element array and sort it so `s[0] <= s[1] <= s[2]`.
   - Validity reduces to two checks: `s[0] > 0` and `s[0] + s[1] > s[2]` (if the two shortest sides exceed the longest, all three inequalities hold).
   - Classification reduces to adjacent comparisons:
     - **Equilateral:** valid and `s[0] == s[2]`
     - **Isosceles:** valid and `s[0] == s[1] || s[1] == s[2]`
     - **Scalene:** valid and `s[0] != s[1] && s[1] != s[2]`
   - **Trade-off:** Uses a small 3-`double` local array (24 bytes) and up to 3 comparisons/swaps, making validity and scalene checks single-pass and easier to read.

### Worked Example

- Input `{ 4, 3, 4 }`:
  - Sorted: `[3, 4, 4]`.
  - Validity: `3 > 0` and `3 + 4 > 4` (`7 > 4`, true).
  - Adjacent pairs: `s[1] == s[2]` (`4 == 4`), so `is_isosceles` is `true`, `is_equilateral` is `false`, `is_scalene` is `false`.
- Input `{ 1, 1, 3 }`:
  - Sorted: `[1, 1, 3]`.
  - Validity: `1 + 1 > 3` (`2 > 3`, false), so all three predicates return `false`.
