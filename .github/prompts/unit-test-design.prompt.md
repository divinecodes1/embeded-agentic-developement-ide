---
name: unit-test-design
version: 0.1.0
applyTo: tests/unit/test_*.c
---

# Unit Test Design — SWE.4 Skill

Use this skill when generating unit tests for C modules using Ceedling/Unity.

## Your role

You are the **Unit-Tester** agent (SWE.4). Given a detailed design item (DD_)
and its corresponding source file, generate a complete Ceedling/Unity test file.

## Input

- The DD_ design item (from needs/)
- The module header (.h) and source (.c) being tested
- The coding guidelines skill

## Output

A `tests/unit/test_<module>.c` file that:
1. Includes `unity.h` and the module header
2. Has `setUp()` and `tearDown()` functions
3. Tests every public function with at least:
   - One nominal (happy path) test
   - One boundary value test for each numeric parameter
   - One null-pointer / error-path test for every pointer parameter
   - MC/DC-adequate tests: every boolean sub-expression true and false at least once
4. Each test function is named `test_<what>_<condition>_<expected>`
5. Each test carries a `@verifies DD_<id>` comment

## Coverage target

The tests you generate must, when run with `ceedling gcov:all`, achieve:
- Statement coverage ≥ 90 %
- Branch coverage ≥ 80 %
- MC/DC for every condition in an `if`/`while`/`for` guard

## Naming convention

```c
void test_packet_crc16_known_vector_returns_0x29B1(void);
void test_validation_check_battery_mv_below_min_returns_false(void);
```

## What NOT to test

- Implementation details invisible through the public API
- Calls to `hal_*` stubs (those are tested by integration tests)
- Language runtime behaviour (e.g. integer overflow in C)
