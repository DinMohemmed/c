# Maintenance Guide: `saddle-points`

## Complexity Study of `is_greatest_in_row` (R48-T005)

### Algorithm Cost & Invariant

In `exercises/practice/saddle-points/.meta/example.c`, `is_greatest_in_row(int16_t row, int16_t column, size_t columns, uint8_t matrix[][columns])` checks whether `matrix[row][column]` is greater than or equal to every element in `matrix[row]`:

- **Worst-case time per call:** `O(columns)` — scans all `columns` entries in `matrix[row]` when `candidate` is the row maximum (or only exceeded at the final column), performing `columns` comparisons.
- **Best-case time per call:** `O(1)` — exits early on `c = 0` when `matrix[row][0] > candidate`.
- **Auxiliary space:** `O(1)` — uses only `candidate` and loop index `c`.
- **Caller cost in `saddle_points()`:** `saddle_points()` invokes `is_greatest_in_row()` once for every `(row, column)` cell (`rows * columns` calls), yielding `O(rows * columns^2)` total row-scan comparisons in the worst case (when every element in a row is maximal, e.g. all-equal rows).

### Supported Input Domain

- `saddle_points()` accepts `size_t rows, size_t columns` and `uint8_t matrix[][columns]` (`uint8_t` values `0..255`).
- Because `is_greatest_in_row()` and `is_least_in_column()` take `int16_t row, int16_t column`, indices are bounded by `INT16_MAX` (`32,767`).

### Measured Inputs & Timings

Measurements were taken inside a compiled C harness (`-std=c99 -O2`) using `clock_gettime(CLOCK_MONOTONIC, ...)` around `saddle_points(1, columns, matrix)` on a single-row all-equal matrix (every cell equal to `5`, matching the single-row maximum-value specification). Correctness (`actual->count == columns` and every `(1, col)` coordinate) was asserted **before** timing. Compilation time and process-startup overhead are excluded from the reported medians.

| Matrix Size (`rows x columns`) | Repetitions | `is_greatest_in_row` Comparisons | Median Algorithm Time (`us`) |
|---|---|---|---|
| `1 x 1000` | 7 | `1,000,000` (`1000^2`) | `685.0` |
| `1 x 2000` | 7 | `4,000,000` (`2000^2`) | `2267.0` |
| `1 x 4000` | 7 | `16,000,000` (`4000^2`) | `5281.0` |

### Limits of the Conclusion

- Measurements reflect worst-case row scans on `1 x columns` all-equal matrices; matrices with distinct values exit early in `is_greatest_in_row()` on most cells.
- On `1 x columns` all-equal matrices, every cell is also appended via `add()`, which calls `realloc()` on each insertion (`O(columns^2)` total point copies in addition to row scans).
- Indices above `INT16_MAX` (`32,767`) would overflow the `int16_t` parameters of `is_greatest_in_row()`.

### Verification Command

```bash
python3 work/R48-T005/check.py
```
