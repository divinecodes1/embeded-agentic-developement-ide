# esd-ai-toolchain Docker Image

This image provides the deterministic toolchain used by all ESD AI verification
gates. Tools run inside this container, isolated from the host.

## Included tools (Sprint 1 / M0)

| Tool | Version | Purpose |
|---|---|---|
| GCC 14 | 14.x | Host-side build (`-fcondition-coverage` for MC/DC) |
| Clang / clang-tidy | 18.x | Static analysis (G2) |
| CMake + Ninja | 3.28+ / 1.11+ | Build system (G1) |
| cppcheck | 2.14+ | MISRA C check (G2) |
| Ceedling 0.32 | 0.32.0 | Unity+CMock unit tests (G3) |
| gcovr | 8.2 | Coverage reports JSON (G4) |
| arm-none-eabi-gcc | 13.x | Cross-compile for ARM Cortex-M (D3) |
| Python 3 + pytest | 3.12 / 8.3 | Python-side testing |

## Not yet included (Sprint 2+)

- ESP-IDF (Sprint 2)
- Frama-C / CBMC (M3)
- Renode / QEMU (M4)
- labgrid / python-can (M4)

## Build

```bash
docker build -t esd-ai-toolchain:latest toolchain/
```

## Run a build

```bash
docker run --rm \
  -v $(pwd)/examples/esp32-sensor-logger:/workspace \
  esd-ai-toolchain:latest \
  bash -c "cd /workspace && cmake --preset host-test && cmake --build build/host"
```

## Security

- Runs as non-root user `esd`
- No network access inside gates (MCP server starts the container with `--network none`)
- Only `/workspace` is mounted; host filesystem not accessible
- Resource limits applied by the MCP server per tool call
