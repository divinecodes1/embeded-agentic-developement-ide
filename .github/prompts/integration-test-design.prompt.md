# Integration Test Design — SWE.5 Skill

**Applies to:** SWE.5 Software Integration and Integration Test  
**Used by:** Integrator agent, Unit-Tester agent (integration mode)

---

## Purpose

Generate integration test scenarios that verify the **interfaces** and **interactions**
between software components, as defined by the `SWA_` architecture items.

Integration tests differ from unit tests:
- **Unit tests** mock all collaborators and test a single function in isolation.
- **Integration tests** connect real components; only hardware I/O is stubbed or simulated.

---

## Input Information Required

Before designing integration tests you need:

1. The `SWA_` IDs being integrated and their interface definitions (`.h` files).
2. The `SWRQ_` requirements the components must satisfy.
3. The execution environment: `host` (no hardware), `sim` (Renode/QEMU), or `hil` (real board).
4. Known failure modes from FMEA or safety analysis (if available).

---

## Test Scenario Template

Each scenario is a C file `tests/integration/it_<swa_id>_<scenario_name>.c`:

```c
/**
 * @file  it_SWA_NNN_scenario_name.c
 * @brief Integration test: <one-line description>.
 *
 * @verifies SWA_NNN, SWRQ_NNN
 * @env      host | sim | hil
 */
#include "unity.h"
#include "<component_under_test>.h"
/* Only stub out hardware I/O — use real component implementations */

void setUp(void) { /* initialise shared state */ }
void tearDown(void) { /* release resources */ }

void test_<component>_<scenario>(void) {
    /* Arrange */

    /* Act */

    /* Assert */
    TEST_ASSERT_...();
}
```

---

## Scenario Categories to Cover

For each SWA component, design tests in these categories:

### 1. Nominal Path
- All inputs valid, expected outputs produced.
- Verify data flows through the full component stack (not just the function under test).

### 2. Boundary / Stress
- Maximum and minimum valid inputs.
- Rapid successive calls (stress the queue/buffer management).
- Fill-to-capacity scenarios for ring buffers, FIFO queues, etc.

### 3. Fault Injection
- Inject CRC errors, corrupted headers, or out-of-range values at the interface.
- Verify error codes are propagated correctly without state corruption.

### 4. State Machine Coverage
- Transition through all valid state machine arcs.
- Attempt invalid transitions and verify rejection.

### 5. Timing (sim/hil only)
- Test with realistic timing (e.g. sensor data at 100 Hz, 1000 Hz).
- Verify no data is lost under worst-case scheduling.

---

## Evidence Requirements

Each integration test run must produce:
- JUnit XML at `evidence/it-<scenario>-<uuid>.xml`
- Coverage JSON at `evidence/coverage-it-<scenario>-<uuid>.json`
- Simulation trace (if sim): `evidence/sim-trace-<scenario>-<uuid>.json`

All evidence paths must appear in the provenance record.

---

## Naming Conventions

| Item | Pattern | Example |
|---|---|---|
| Test file | `it_<swa_id>_<scenario>.c` | `it_SWA_003_ringbuf_wrap.c` |
| Test function | `test_<component>_<scenario>` | `test_ringbuf_wrap_around` |
| Scenario tag | `IT_<SWA_ID>_<scenario>` | `IT_SWA_003_ringbuf_wrap` |

---

## Checklist Before Marking Integration Test Complete

- [ ] Every `SWA_` in scope has at least one nominal + one fault-injection scenario.
- [ ] All tests pass with exit code 0.
- [ ] Line coverage ≥ 90%, Branch coverage ≥ 80% across integrated components.
- [ ] JUnit XML + coverage JSON written to `evidence/`.
- [ ] Provenance record committed to `evidence/`.
- [ ] `gap_report` shows 0 trace violations.
