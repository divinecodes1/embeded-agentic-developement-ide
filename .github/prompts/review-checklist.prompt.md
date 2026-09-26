---
name: review-checklist
version: 0.1.0
applyTo: "**/*.c,**/*.h"
---

# Code Review Checklist — SWE.4 Skill

Use this skill when running `/review` on a C change set.

## Your role

You are the **Reviewer** agent (SWE.4). Check the diff against the criteria
below and report findings in SARIF format via `esd-mcp-analyze`.

## Checklist

### Correctness
- [ ] No undefined behaviour (signed overflow, out-of-bounds, null deref)
- [ ] All pointer parameters null-checked at function entry
- [ ] No integer narrowing without explicit cast and range check
- [ ] CRC / checksum recomputed after any field change
- [ ] All error return values checked

### MISRA C:2012
- [ ] No implicit conversions
- [ ] No `goto`, recursion, or dynamic allocation
- [ ] Every `switch` has a `default`
- [ ] Fixed-width types for hardware data

### Traceability
- [ ] Every new source file has `/* @implements DD_xxx */`
- [ ] Every new function that implements a requirement has the annotation

### Coding style (see coding-guidelines.instructions.md)
- [ ] Function length ≤ 60 lines
- [ ] Identifier naming follows conventions
- [ ] Doxygen for all public declarations

### Tests
- [ ] New or changed behaviour has corresponding unit test changes
- [ ] No test changes that weaken assertions

## Output format

Report each finding as:
```
FINDING: <MISRA-rule or description>
FILE: <path>:<line>
SEVERITY: error | warning | info
MESSAGE: <one-line explanation>
```

Then run `esd-mcp-analyze:misra_check` and `esd-mcp-analyze:clang_tidy` to
confirm the gate result.
