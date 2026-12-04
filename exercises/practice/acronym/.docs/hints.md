# Hints

## C String Representation & `is_first_letter_of_word`

In C, `abbreviate(const char *phrase)` receives a **null-terminated byte string** (`'\0'`-terminated) rather than an explicit array length, and returns a heap-allocated null-terminated string (`calloc` / `malloc`) that the caller frees (`free()`).

Inside the reference implementation, `is_first_letter_of_word(int character, int preceding_character)` relies on scanning up to `phrase[i] != '\0'` starting from `i = 1`:
- Starting at `i = 1` ensures `phrase[i - 1]` is always valid (index `0` is handled separately as the first word, provided `phrase != NULL && phrase[0] != '\0'`).
- Stopping at `phrase[i] != '\0'` prevents reading past the end of the string.
- Only `' '`, `'-'`, and `'_'` act as word separators; other punctuation (such as `'\''` in `"Halley's Comet"`) does not start a new word.
- When calling `isalpha(...)` from `<ctype.h>`, cast `char` to `(unsigned char)` to avoid undefined behavior on negative `char` values.

### Standalone Micro-Example

```c
#include <ctype.h>
#include <stdbool.h>
#include <stdio.h>

static bool is_word_start(int ch, int prev)
{
   return isalpha((unsigned char)ch) &&
          (prev == ' ' || prev == '-' || prev == '_');
}

static int count_starts(const char *s)
{
   if (s == NULL || s[0] == '\0')
      return 0;
   int count = 1;
   for (size_t i = 1; s[i] != '\0'; ++i) {
      if (is_word_start(s[i], s[i - 1]))
         ++count;
   }
   return count;
}

int main(void)
{
   printf("a-b -> %d\n", count_starts("a-b"));
   printf("a'b -> %d\n", count_starts("a'b"));
   return 0;
}
```

**Expected output:**

```text
a-b -> 2
a'b -> 1
```

In `"a-b"`, `'-'` is a word separator so `'b'` increments the count to `2`. In `"a'b"`, `'\''` is not a separator so `'b'` is ignored and the count stays `1`.

### Language References

- [Null-terminated byte strings (`'\0'`)](https://en.cppreference.com/w/c/string/byte)
- [`isalpha` in `<ctype.h>`](https://en.cppreference.com/w/c/string/byte/isalpha)
