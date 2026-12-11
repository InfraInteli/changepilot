# Stage 1: Builder
FROM python:3.12-slim AS builder

WORKDIR /build
COPY pyproject.toml .
COPY changepilot/ ./changepilot/

RUN pip install --no-cache-dir --prefix=/install .

# Stage 2: Minimal Runtime
FROM python:3.12-slim

LABEL org.opencontainers.image.title="changepilot"
LABEL org.opencontainers.image.description="Workload-aware datacenter pre-flight risk engine (Redfish/Integrity + K8s/Slurm)"
LABEL org.opencontainers.image.licenses="Apache-2.0"

RUN useradd --create-home --shell /bin/bash changepilot
USER changepilot
WORKDIR /home/changepilot

COPY --from=builder /install /usr/local

ENV FORCE_COLOR=1
ENV PYTHONUNBUFFERED=1

ENTRYPOINT ["changepilot"]
CMD ["--help"]
