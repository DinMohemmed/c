# Maintenance Guide: `palindrome-products`

## Mutation-Driven Regression Check (R48-T003)

### Target Function & Mutant

In `exercises/practice/palindrome-products/.meta/example.c`, `palindrome(int n)` checks whether `n` is a palindrome by reversing the second half of its digits into `tail` while reducing `n`:

```c
   return (n == tail)          /* even length */
          || (n == tail / 10); /* odd length - discard the middle */
```

- **Deliberate mutant (applied only in a scratch copy):** Remove the odd-length branch `|| (n == tail / 10)` so the return statement becomes:
  ```c
  return (n == tail);
  ```
- **Assumption exposed:** Reversing half the digits without discarding the middle digit rejects all odd-length palindromes (`1`, `9`, `121`, `10201`, etc.).

### Rejecting Test Case & Smallest Diagnostic Input

- **Canonical UUID:** `5cff78fe-cf02-459d-85c2-ce584679f887`
- **Canonical description:** `"find the smallest palindrome from single digit factors"`
- **Unity test function:** `test_smallest_palindrome_from_single_digit_factors` in `exercises/practice/palindrome-products/test_palindrome_products.c`
- **Smallest test input in suite:** `get_palindrome_product(1, 9)` (minimal spec input for a single odd-length palindrome is `[1, 1]`, yielding `1` with factor `(1, 1)`).
- **Expected behavior (original reference):** `palindrome(1)` returns `true` (`0 == 1 / 10`), `product->smallest == 1`, factor `(1, 1)`, and all **13 / 13** tests pass (`0 Failures, 0 Ignored`).
- **Actual behavior (mutated reference):** `palindrome(1)` returns `false` (`0 != 1`), `test_smallest_palindrome_from_single_digit_factors` fails, and `make test` exits non-zero.

### Verification Command

```bash
python3 work/R48-T003/check.py
```
