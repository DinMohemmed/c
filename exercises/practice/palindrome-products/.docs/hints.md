# Hints

## General

- Both bounds `from` and `to` are **inclusive**, and a palindrome product may have multiple factor pairs within `[from, to]` (all pairs should be returned).
- Make sure `from > to` and ranges with no palindrome products populate `result->error` with the expected message rather than leaving it uninitialized.

## Debugging Odd-Length Palindromes

If your palindrome check reverses only half of the digits (splitting the number into two halves), remember to handle **odd-length** palindromes where the middle digit stays on one half:

- **Diagnostic input:** `get_palindrome_product(1, 9)` (smallest palindrome is `1`, factor pair `(1, 1)`) or `get_palindrome_product(10, 99)` (smallest palindrome is `121`, factor pair `(11, 11)`).
- A single-digit number like `1` or a 3-digit number like `121` has an odd number of digits, so comparing only `left == right` without discarding the middle digit will reject valid palindromes.
- Also verify edge cases like `0` (palindromic) and non-zero numbers ending in `0` such as `10` (not palindromic, since leading zeros are not allowed).
