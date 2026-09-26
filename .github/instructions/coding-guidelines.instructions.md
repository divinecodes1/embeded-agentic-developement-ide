---
applyTo: "examples/**/src/**/*.c,examples/**/src/**/*.h"
---

# ESD AI — C Coding Guidelines

These guidelines apply to all C source files under `src/`. They are derived
from MISRA C:2012 and the project's safety requirements.

---

## Language

- C11 (`-std=c11`). No C++.
- All files compile with `-Wall -Wextra -Werror`. Zero warnings are required.
- No implicit function declarations. Every function is declared in a header
  before first use.

## Identifiers

- Macros: `UPPER_SNAKE_CASE`
- Types: `PascalCase` with a module prefix (e.g. `HalImuSample`, `SensorPacket`)
- Functions: `module_verb_noun` (e.g. `hal_imu_read`, `packet_crc16`)
- Local variables: `lower_snake_case`
- No single-letter identifiers except loop counters `i`, `j`, `k`.

## Headers

- Every `.c` file has a matching `.h` with include guards `#ifndef FILE_H / #define FILE_H / #endif`.
- System headers included before project headers.
- No circular includes.

## Types

- Use `<stdint.h>` fixed-width types (`uint8_t`, `int32_t`, etc.) for
  hardware-facing data.
- Use `size_t` for sizes and lengths.
- Use `bool` from `<stdbool.h>` for boolean values. Never use `int` as bool.
- Explicit casts for all arithmetic that changes signedness or width.

## Functions

- Single responsibility: one function does one thing.
- Maximum function length: 60 lines (executable statements, excluding comments).
- All parameters validated at the top (null pointer check for pointer params).
- Every function returns a status (`int` / `bool`) if it can fail.
  Void only for functions that cannot fail by design.
- No recursion.

## Memory

- No dynamic memory allocation (`malloc`/`free`) in firmware modules.
- Stack usage must be deterministic and bounded.
- Ring buffers and static pools for all buffering.

## MISRA C:2012 compliance

- Rules 1–21 (mandatory) must all pass in `cppcheck --addon=misra`.
- Required rules treated as advisory during M0; all new findings blocked from M1.
- No `goto`.
- No implicit integer conversions; all conversions explicit.
- Every `switch` has a `default` clause.
- No fall-through in `switch` cases.

## Traceability

- Every source file that implements a design item carries the annotation:
  ```c
  /* @implements DD_<id> */
  ```
  at the top of the file (after the file docstring).
- This tag is parsed by `esd-mcp-trace` to satisfy trace rule R4.

## Comments

- Doxygen `/** ... */` style for all public API declarations.
- `/* ... */` for inline explanatory comments. No `//` comments.
- Every `#define` constant has a one-line comment explaining its meaning and unit.
