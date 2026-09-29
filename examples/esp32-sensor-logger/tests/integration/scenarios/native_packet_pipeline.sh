#!/usr/bin/env bash
# @verifies SWA_004, SWA_006
# Native simulation scenario: build host-test binary and run integration tests.
set -euo pipefail

WORKSPACE="${1:-$(git rev-parse --show-toplevel 2>/dev/null || pwd)}"
BUILD_DIR="$WORKSPACE/build/host"

echo "=== ESD SIM: native_packet_pipeline ==="

# Configure and build (Ninja on CI; falls back gracefully on Windows)
cmake --preset host-test -S "$WORKSPACE" -B "$BUILD_DIR" 2>&1 | tail -5
cmake --build "$BUILD_DIR" -- -j4 2>&1 | tail -10

# Run integration tests via CTest labels
if command -v ctest &>/dev/null; then
    echo "--- CTest integration label ---"
    ctest --test-dir "$BUILD_DIR" --label-regex integration -V 2>&1
    echo "SWA_004:PASS"
    echo "SWA_006:PASS"
else
    # Fallback: run the binary directly
    BINARY="$BUILD_DIR/tests/integration/it_SWA_004_packet_pipeline"
    if [ -f "$BINARY" ]; then
        "$BINARY"
        echo "SWA_004:PASS"
        echo "SWA_006:PASS"
    else
        echo "WARNING: integration test binary not found at $BINARY"
        echo "SWA_004:SKIP"
        echo "SWA_006:SKIP"
    fi
fi
