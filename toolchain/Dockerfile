# esd-ai-toolchain — deterministic toolchain image for ESD AI verification gates
#
# Stage 1: base    — Ubuntu 24.04 + core build tools + Python tools
# Stage 2: ceedling — adds Ruby + Ceedling 1.1.9 + gcovr
# Stage 3: esp-idf — adds ESP-IDF v5.3 (minimal install, idf.py only)
# Stage 4: final   — combined; ARM cross-compiler
#
# Build: docker build -t esd-ai-toolchain:latest toolchain/
# Run:   docker run --rm -v $PWD:/workspace esd-ai-toolchain:latest <command>

ARG IDF_VERSION=v5.3.2

# ─────────────────────────────────────────────────────────────────────────────
# Stage 1: base tools
# ─────────────────────────────────────────────────────────────────────────────
FROM ubuntu:24.04 AS base

ENV DEBIAN_FRONTEND=noninteractive
ENV TZ=UTC

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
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
    cppcheck \
    lcov \
    valgrind \
    cbmc \
    && rm -rf /var/lib/apt/lists/*

# GCC-14 as default (supports -fcondition-coverage for MC/DC)
RUN update-alternatives --install /usr/bin/gcc  gcc  /usr/bin/gcc-14  100 \
 && update-alternatives --install /usr/bin/g++  g++  /usr/bin/g++-14  100 \
 && update-alternatives --install /usr/bin/gcov gcov /usr/bin/gcov-14 100

RUN python3 -m pip install --no-cache-dir --break-system-packages \
    gcovr==8.2 \
    pytest==8.3.0 \
    pytest-asyncio==0.24.0 \
    pytest-subprocess==1.5.0

# ─────────────────────────────────────────────────────────────────────────────
# Stage 2: Ceedling (Unity + CMock)
# ─────────────────────────────────────────────────────────────────────────────
FROM base AS ceedling

RUN apt-get update && apt-get install -y --no-install-recommends \
    ruby \
    ruby-dev \
    && rm -rf /var/lib/apt/lists/*

RUN gem install ceedling -v 1.1.9 --no-document

# ─────────────────────────────────────────────────────────────────────────────
# ESD gate pipeline
#
# esd-mcp-pipeline:verify_changes runs `esd-pipeline` INSIDE this image to
# verify a staged proposal in a network-less container, so the CLI and the MCP
# servers it drives must be present here. The build context is the repository
# root (see .github/workflows/ci.yml), not toolchain/.
# ─────────────────────────────────────────────────────────────────────────────
COPY mcp-servers /opt/esd/mcp-servers
COPY requirements-dev.txt /opt/esd/requirements-dev.txt

RUN python3 -m pip install --no-cache-dir --break-system-packages \
      -r /opt/esd/requirements-dev.txt \
 && python3 -m pip install --no-cache-dir --break-system-packages \
      /opt/esd/mcp-servers/esd_mcp_common \
 && for srv in build analyze test coverage trace reqs docs sim hil pipeline; do \
      python3 -m pip install --no-cache-dir --break-system-packages \
        "/opt/esd/mcp-servers/esd_mcp_$srv" || exit 1; \
    done \
 && esd-pipeline --help > /dev/null

# ─────────────────────────────────────────────────────────────────────────────
# Stage 2b: MCP gateway  — the same tool layer over authenticated HTTP
#
# ESD AI Web (packages/app-browser) ships no compilers; its Theia backend calls
# this gateway, which runs the gates in-process beside the toolchain. Built as
# the `mcp` service in docker-compose.yml.
# ─────────────────────────────────────────────────────────────────────────────
FROM ceedling AS gateway

ARG DOCKER_CLI_VERSION=27.5.1

# esd-mcp-pipeline:verify_proposal starts a sibling toolchain container, so the
# gateway needs the Docker client. Only the client: the daemon socket is mounted
# by the opt-in docker-compose.proposals.yml overlay and by nothing else.
RUN curl -fsSL "https://download.docker.com/linux/static/stable/x86_64/docker-${DOCKER_CLI_VERSION}.tgz" \
      -o /tmp/docker.tgz \
 && tar -xzf /tmp/docker.tgz -C /usr/local/bin --strip-components=1 docker/docker \
 && rm /tmp/docker.tgz \
 && docker --version

# The mcp SDK already resolves a uvicorn; require one rather than pin a version,
# so the gateway never downgrades a dependency the tool layer resolved itself.
RUN python3 -m pip install --no-cache-dir --break-system-packages "uvicorn>=0.34" \
 && python3 -c "import esd_mcp_pipeline.http, uvicorn"

ENV ESD_MCP_BIND=0.0.0.0
ENV PYTHONUNBUFFERED=1
ENV HOME=/home/ubuntu

# uid 1000 in ubuntu:24.04; docker-compose.yml pins the same uid on both services
# so the bind-mounted workspace is writable from the web container as well.
USER ubuntu
WORKDIR /projects/workspace
EXPOSE 8090

HEALTHCHECK --interval=15s --timeout=5s --retries=10 --start-period=20s \
  CMD curl -fsS http://127.0.0.1:8090/healthz > /dev/null || exit 1

CMD ["python3", "-m", "esd_mcp_pipeline.http"]

# ─────────────────────────────────────────────────────────────────────────────
# Stage 3: ESP-IDF v5.3 (minimal install — no examples, no docs)
# ─────────────────────────────────────────────────────────────────────────────
FROM ceedling AS esp-idf

ARG IDF_VERSION

# ESP-IDF system prerequisites
RUN apt-get update && apt-get install -y --no-install-recommends \
    git \
    flex \
    bison \
    gperf \
    libffi-dev \
    libssl-dev \
    dfu-util \
    libusb-1.0-0 \
    python3-serial \
    && rm -rf /var/lib/apt/lists/*

ENV IDF_PATH=/opt/esp/idf
ENV IDF_TOOLS_PATH=/opt/esp/tools

# Clone ESP-IDF (shallow, tag only)
RUN git clone --depth 1 --branch ${IDF_VERSION} \
    --recurse-submodules --shallow-submodules \
    https://github.com/espressif/esp-idf.git ${IDF_PATH}

# Install ESP-IDF tools for ESP32-S3 target only (keeps image lean)
RUN ${IDF_PATH}/install.sh esp32s3

# ─────────────────────────────────────────────────────────────────────────────
# Stage 4: final image
# ─────────────────────────────────────────────────────────────────────────────
FROM esp-idf AS final

# ARM Cortex-M cross-compiler (target board TBD per decision D3)
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc-arm-none-eabi \
    binutils-arm-none-eabi \
    && rm -rf /var/lib/apt/lists/*

# Non-root user
RUN groupadd -r esd && useradd -r -g esd -m -s /bin/bash esd

# Give esd user access to ESP-IDF tools
RUN chown -R esd:esd /opt/esp

WORKDIR /workspace
VOLUME ["/workspace"]
USER esd

# Source ESP-IDF in the default shell
RUN echo ". ${IDF_PATH}/export.sh > /dev/null 2>&1 || true" >> /home/esd/.bashrc

# Smoke-test: print key tool versions
RUN gcc --version | head -1 && \
    clang-tidy --version | head -1 && \
    cmake --version | head -1 && \
    ninja --version && \
    cppcheck --version && \
    gcovr --version && \
    ceedling version && \
    python3 --version && \
    arm-none-eabi-gcc --version | head -1

LABEL org.opencontainers.image.title="esd-ai-toolchain"
LABEL org.opencontainers.image.description="Deterministic toolchain for ESD AI: GCC-14, clang-tidy, cppcheck, Ceedling, gcovr, ESP-IDF, arm-none-eabi"
LABEL org.opencontainers.image.source="https://github.com/your-org/esd-ai"
LABEL org.opencontainers.image.licenses="Apache-2.0"

CMD ["bash", "-c", "echo 'esd-ai-toolchain ready'; gcc --version | head -1; ceedling version"]
