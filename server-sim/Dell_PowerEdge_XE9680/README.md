# Dell PowerEdge XE9680 Hardware Simulator

A containerized digital twin of a **Dell PowerEdge XE9680** AI server for testing `changepilot` pre-flight and post-flight validation workflows without physical hardware.

## Architecture

Each simulated server instance consists of two isolated Docker containers driven by `../../telemetry/inventory.yaml`:

1. **`mock_idrac` (Out-of-Band BMC):** FastAPI Redfish server exposing `/redfish/v1` endpoints for System health, BIOS/iDRAC versions, ConnectX-7 NIC firmware, 8x NVIDIA H100 SXM5 GPUs, and `TaskService` job queues.
2. **`mock_os` (In-Band Host OS):** Ubuntu 22.04 SSH container providing simulated hardware telemetry via `lspci` (PCIe Gen5 x16 links), `ethtool` (`mlx5_core` driver), and `nvidia-smi` (8x H100 driver, VBIOS, and ECC counters).

---

## Prerequisites

* Docker & Docker Compose v2+
* Python 3.11+ with `pyyaml` installed (via the repository's `.venv`)

---

## Quick Start

All lifecycle commands are driven directly from `../../telemetry/inventory.yaml` using `sim_ctl.py`.

### 1. Start Simulated Server(s)
```bash
# From the repository root:
source .venv/bin/activate
cd server-sim/Dell_PowerEdge_XE9680

# Build and start all servers defined in telemetry/inventory.yaml
python sim_ctl.py up
```

Verify the containers are running:
```bash
docker ps --filter "name=xe9680"
```

### 2. Run ChangePilot Telemetry Audit
Once the simulated server is running, execute the hardware-agnostic audit engine against the same inventory:
```bash
cd ../../telemetry
python audit.py --inventory inventory.yaml
```

---

## Simulating Hardware & Firmware Faults

You can inject pre-flight and post-flight failure conditions at runtime without rebuilding or restarting containers.

### Inject a Stuck / Zombie BMC Job (Pre-Flight Block)
```bash
curl -X POST http://localhost:8443/sim/state \
  -H "Content-Type: application/json" \
  -d '{"zombie_job": true}'
```

### Inject a GPU Uncorrected ECC Error (Post-Flight Regression)
```bash
curl -X POST http://localhost:8443/sim/state \
  -H "Content-Type: application/json" \
  -d '{"gpu_health": "Critical", "gpu_ecc_errors": 12}'
```

### Inject a PCIe Gen5 Lane/Speed Downgrade (In-Band OS)
```bash
docker exec xe9680-node-01-os bash -c "echo DEGRADED_PCIE=true >> /etc/environment"
```

### Reset Server Back to Healthy Baseline
```bash
curl -X POST http://localhost:8443/sim/state \
  -H "Content-Type: application/json" \
  -d '{"zombie_job": false, "gpu_health": "OK", "gpu_ecc_errors": 0}'

docker exec xe9680-node-01-os sed -i '/DEGRADED_PCIE/d' /etc/environment
```

---

## Scaling to Multiple Simulated Servers

To simulate a multi-node cluster, add additional server entries with unique `server_id`, `bmc_url` ports, and `os_port` values to `telemetry/inventory.yaml`:

```yaml
servers:
  - server_id: "xe9680-node-01"
    bmc_url: "http://localhost:8443"
    os_port: 2222
    # ...
  - server_id: "xe9680-node-02"
    bmc_url: "http://localhost:8444"
    os_port: 2223
    # ...
```

Then run `python sim_ctl.py up` to automatically spin up isolated container pairs for every node in the inventory.

---

## Teardown

Stop and remove all simulated server containers:
```bash
python sim_ctl.py down
```
