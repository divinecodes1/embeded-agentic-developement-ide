# esd-ai-toolchain — deterministic toolchain image for ESD AI verification gates
#
# Stage 1: base — Ubuntu 24.04 LTS with core build tools
# Stage 2: ceedling — adds Ruby + Ceedling + gcovr
# Stage 3: final — combined image (ESP-IDF added in Sprint 2)
#
# Build: docker build -t esd-ai-toolchain:latest toolchain/
# Run:   docker run --rm -v $PWD:/workspace esd-ai-toolchain:latest <command>

# ─────────────────────────────────────────────────────────────────────────────
# Stage 1: base tools
# ─────────────────────────────────────────────────────────────────────────────
FROM ubuntu:24.04 AS base

ENV DEBIAN_FRONTEND=noninteractive
ENV TZ=UTC

# Core build tools + C/C++ toolchain
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    gcc \
    g++ \
    gcc-14 \
    g++-14 \
    clang \
    clang-tidy \
    cmake \
    ninja-build \
    make \
    git \
    curl \
    wget \
    ca-certificates \
    python3 \
    python3-pip \
    python3-venv \
    # cppcheck for MISRA analysis
    cppcheck \
    # gcov is part of gcc
    # lcov for coverage reports
    lcov \
    # for valgrind host-side testing
    valgrind \
    && rm -rf /var/lib/apt/lists/*

# Use GCC-14 by default (supports -fcondition-coverage for MC/DC)
RUN update-alternatives --install /usr/bin/gcc gcc /usr/bin/gcc-14 100 \
    && update-alternatives --install /usr/bin/g++ g++ /usr/bin/g++-14 100

# Python tools: gcovr, pytest
RUN python3 -m pip install --no-cache-dir --break-system-packages \
    gcovr==8.2 \
    pytest==8.3.0 \
    pytest-subprocess==1.5.0

# ─────────────────────────────────────────────────────────────────────────────
# Stage 2: Ceedling (Unity + CMock unit test framework for C)
# ─────────────────────────────────────────────────────────────────────────────
FROM base AS ceedling

RUN apt-get update && apt-get install -y --no-install-recommends \
    ruby \
    ruby-dev \
    && rm -rf /var/lib/apt/lists/*

# Pin Ceedling version for reproducibility
RUN gem install ceedling -v 0.32.0 --no-document

# ─────────────────────────────────────────────────────────────────────────────
# Stage 3: final image
# ─────────────────────────────────────────────────────────────────────────────
FROM ceedling AS final

# Add ARM cross-compiler (for Cortex-M target boards — target board TBD per D3)
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc-arm-none-eabi \
    binutils-arm-none-eabi \
    && rm -rf /var/lib/apt/lists/*

# Set up a non-root user for security
RUN groupadd -r esd && useradd -r -g esd -m -s /bin/bash esd

# Workspace mount point
WORKDIR /workspace

# Path jail: only /workspace is writable; /tmp for build artifacts
VOLUME ["/workspace"]

# Default user
USER esd

# Verify key tools are present and print versions
RUN gcc --version && \
    clang-tidy --version && \
    cmake --version && \
    ninja --version && \
    cppcheck --version && \
    gcovr --version && \
    ceedling version && \
    python3 --version

LABEL org.opencontainers.image.title="esd-ai-toolchain"
LABEL org.opencontainers.image.description="Deterministic toolchain for ESD AI verification gates"
LABEL org.opencontainers.image.source="https://github.com/your-org/esd-ai"
LABEL org.opencontainers.image.licenses="Apache-2.0"

# Default: print help
CMD ["bash", "-c", "echo 'esd-ai-toolchain ready. Available: gcc, clang-tidy, cmake, ninja, cppcheck, ceedling, gcovr, pytest'"]
