# Hints

## C Representation & Buffer Ownership

In C, `void two_fer(char *buffer, const char *name)` writes the null-terminated response into a caller-allocated `char` buffer rather than returning a heap-allocated string:

- **Caller-owned buffer:** The test suite provides `char response[100]` (`BUFFER_SIZE == 100`) and passes it as `buffer`. Because `two_fer` returns `void` and takes no explicit capacity parameter, the implementation must write a valid `'\0'`-terminated string without overflowing that buffer (e.g., bounded formatting such as `snprintf` within `BUFFER_SIZE`).
- **Missing name in C:** The `"no name given"` case is represented by passing `NULL` for `name`, which produces `"One for you, one for me."`.
- **Exact interpolation:** Non-`NULL` names are formatted verbatim into `"One for %s, one for me."` with no coercion, trimming, or case changes.

## Contract Walkthrough & Decision Table

| Canonical UUID | Case Description | C Input (`name`) | Expected `buffer` Output | Why It Follows from the Spec |
|---|---|---|---|---|
| `1cf3e15a-a3d7-4a87-aeb3-ba1b43bc8dce` | `"no name given"` | `NULL` | `"One for you, one for me."` | No name is known (`NULL` in C), so `"you"` substitutes for the recipient. |
| `b4c6dbb8-b4fb-42c2-bafd-10785abe7709` | `"a name given"` | `"Alice"` | `"One for Alice, one for me."` | Known name `"Alice"` is interpolated verbatim into `"One for <name>, one for me."`. |
| `3549048d-1a6e-4653-9a79-b0bda163e8d5` | `"another name given"` | `"Bob"` | `"One for Bob, one for me."` | Known name `"Bob"` is interpolated verbatim into `"One for <name>, one for me."`. |

## Unspecified Behavior (Outside the Exercise Contract)

The specification and C test suite leave the following inputs and error conditions **unspecified** (do not invent extra validation, exception, or coercion rules for them):

- **Empty or whitespace-only strings (`""`, `"   "`):** The C tests use `NULL` to represent an absent name; behavior for `""` or whitespace strings is not tested or specified.
- **Error signaling / `buffer == NULL` / small buffers:** `two_fer` returns `void` and takes no length argument, so there is no error return code or specified behavior for `buffer == NULL`, buffers smaller than 100 bytes, or names longer than the caller buffer.
- **Character normalization:** No trimming, case folding, or punctuation filtering is required for `name`.
