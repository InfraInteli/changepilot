# `changepilot` 🛡️⚡

[![License](https://shields.io)](https://opensource.org)
[![Container](https://shields.io)](https://github.com)
[![Standards](https://shields.io)](#)
[![Workloads](https://shields.io)](#)

**Workload-Aware Infrastructure Risk Engine for Bare-Metal, Cloud & AI Datacenters**

`changepilot` is a vendor-neutral, read-only CLI and container by **[InfraInteli](https://github.com)** that correlates **out-of-band hardware & security telemetry** (DMTF Redfish, cryptographic hardware integrity, PCIe/thermal health) with **live workload sensitivity** (Kubernetes, Slurm, stateful storage quorums) *before* you reboot a server or flash firmware.

---

## The Problem: Hardware Tools Don't See Workloads; Workload Tools Don't See Hardware

In modern bare-metal and AI clusters, a single uncoordinated firmware update or node reboot can wipe out hours of distributed GPU training or break a degraded storage quorum.

| Solution Category | Multi-Vendor Hardware (Redfish / Integrity) | Modern Workloads (K8s / Slurm / DBs) | Predictive Reboot & Firmware Risk | The Core Blind Spot |
|---|---|---|---|---|
| **OEM Lifecycle Tools** *(Dell OME, HPE OneView)* | ❌ Single-vendor only | ❌ Hypervisors only | ❌ Assumes OEM bundle is safe | Blind to bare-metal K8s, AI jobs, and other hardware vendors. |
| **AI Cluster Managers** *(NVIDIA BCM)* | ⚠️ NVIDIA-centric | ✅ Slurm & K8s aware | ❌ Imperative flashing only | Executes reboots on command; lacks pre-flight risk scoring. |
| **AIOps / ITSM Risk** *(ServiceNow, IBM AIOps)* | ❌ No BMC / Redfish visibility | ❌ Static CMDB data only | ⚠️ Ticket history, not telemetry | Guesses risk from old tickets instead of live hardware state. |
| **APM / Observability** *(Datadog, Dynatrace)* | ❌ Stops at OS layer | ✅ Deep app & K8s maps | ❌ No BIOS / NIC / GPU awareness | Sees running workloads, but is blind to out-of-band firmware. |
| **Firmware Security** *(Eclypsium, Binarly)* | ✅ Deep UEFI, BMC & integrity checks | ❌ Zero workload awareness | ⚠️ Security CVEs only | Flags security vulnerabilities, not operational outage risk. |
| **`changepilot`** | ✅ **Vendor-neutral Redfish + Integrity** | ✅ **Live K8s, Slurm & quorum state** | ✅ **Pre-flight risk score + safe gate** | **Unifies out-of-band hardware state with live workload sensitivity.** |

---

## What It Catches in Seconds (Example Output)

```text
╭─────────────────────── InfraInteli ChangePilot ───────────────────────╮
│ Node: gpu-node-14 (SYS-821GE-TNHR 8x H100)                            │
│ Planned Action: firmware-update                                       │
│ Pre-Flight Decision: BLOCK (Risk Score: 100/100)                      │
╰───────────────────────────────────────────────────────────────────────╯
┏━━━━━━━━━━┳━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Severity ┃ Layer         ┃ Detected Risk                         ┃ Recommended Action                    ┃
┡━━━━━━━━━━╇━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ MEDIUM   │ HARDWARE      │ Elevated PCIe corrected errors (14)   │ Inspect PCIe riser/GPU seating before │
│          │               │ detected prior to firmware-update.    │ firmware reset triggers fatal error.  │
│ CRITICAL │ INTEGRITY     │ Hardware measurement mismatch on      │ Verify cryptographic firmware         │
│          │               │ BIOS-UEFI (v2.1a).                    │ integrity before applying updates.    │
│ HIGH     │ FIRMWARE      │ NIC-ConnectX-7-0 -> v28.41.1000:      │ Validate host OFED/kernel driver      │
│          │               │ Known RoCEv2 link-flap if OFED <24.04 │ baseline prior to flashing.           │
│ CRITICAL │ WORKLOAD      │ Distributed GPU job 'llama3-70b'      │ Trigger Slurm/PyTorch checkpoint and  │
│          │               │ (slurm) has 48m unsaved progress.     │ graceful drain before reboot.         │
│ CRITICAL │ WORKLOAD      │ Stateful workload 'ceph-osd-nvme-04'  │ Do NOT reboot node until storage/DB   │
│          │               │ has degraded replica quorum.          │ cluster finishes rebalancing.         │
└──────────┴───────────────┴───────────────────────────────────────┴───────────────────────────────────────┘
```

---

## Install Docker on Ubuntu with the Copilot skill

The `ubuntu-docker-install` skill is available at `.agents/skills/ubuntu-docker-install`. In Copilot Chat, run:

```text
Install Docker on this Ubuntu VM using the `ubuntu-docker-install` skill
```

The skill checks the Ubuntu release, CPU architecture, and available disk space, then asks for confirmation before making privileged changes to install Docker Engine and its Compose and Buildx plugins.

## Quickstart: Run via Docker (Zero Python Setup)

Runs as a hardened, non-root container (`changepilot`) with zero agents required on production hosts.

### 1. Run the Simulated Demo (`--mock`)
Test `changepilot` immediately without connecting to a live BMC or cluster:

## Build the local image
```bash
docker build -t changepilot:dev .
```
## Run the same mock check inside a container
```bash
docker run --rm changepilot:dev --node gpu-node-14 --action firmware-update --target-fw 28.41.1000 --mock
```

## running the image from ghcr.io location
```bash
docker run --rm ghcr.io/infrainteli/changepilot:latest \
  check --node gpu-node-14 --action firmware-update --target-fw 28.41.1000 --mock
```

### 2. Run Against Live BMC/Redfish & Kubernetes Cluster
Mount your read-only `kubeconfig` and pass BMC credentials via environment variables:

```bash
docker run --rm \
  --network host \
  -v ~/.kube/config:/home/changepilot/.kube/config:ro \
  -e REDFISH_USER=admin \
  -e REDFISH_PASS='YourBmcPassword' \
  ghcr.io/infrainteli/changepilot:latest \
  check --node gpu-node-14 --bmc 10.20.4.14 --action reboot
```

### 3. Use as a CI/CD, Ansible, or Slurm Maintenance Gate (`--json`)
`changepilot` exits with code `1` when the decision is `BLOCK` (Risk Score ≥ 60), making it drop-in ready for automated maintenance pipelines:

## check the JSON output
```bash
changepilot --node gpu-node-14 --action firmware-update --target-fw 28.41.1000 --mock --json
echo "Exit code: $?"
```

```bash
docker run --rm \
  --network host \
  -v ~/.kube/config:/home/changepilot/.kube/config:ro \
  -e REDFISH_USER=admin \
  -e REDFISH_PASS='YourBmcPassword' \
  ghcr.io/infrainteli/changepilot:latest \
  check --node gpu-node-14 --bmc 10.20.4.14 --action firmware-update --json
```

### 4. Air-Gapped Datacenter Installation
Build locally and export as an offline tarball for restricted out-of-band management networks:

```bash
docker build -t changepilot:0.1.0 .
docker save changepilot:0.1.0 | gzip > changepilot-0.1.0.tar.gz

# On air-gapped bastion host:
docker load < changepilot-0.1.0.tar.gz
```

---

## Alternative: Install via Python (`pip`)

```bash
git clone https://github.com

sudo apt update && sudo apt install -y python3-venv
python3 -m venv .venv
source .venv/bin/activate

cd changepilot
pip install -e .

changepilot --node gpu-node-14 --action firmware-update --target-fw 28.41.1000 --mock

```

---

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `REDFISH_USER` | `admin` | BMC / iDRAC / iLO Redfish username |
| `REDFISH_PASS` | `""` | BMC / iDRAC / iLO Redfish password |
| `REDFISH_VERIFY_SSL` | `false` | Set to `true` to enforce TLS certificate verification on BMCs |
| `KUBECONFIG` | `~/.kube/config` | Path to Kubernetes config file (automatically falls back to in-cluster auth) |

---

## Architecture: Open-Core + Enterprise AI Agency ([InfraInteli](https://github.com))

```text
+-------------------------------------------------------------------------+

|               COMMERCIAL LAYER (InfraInteli Enterprise / AI)            |
|  - Fleet-Wide Telemetry & Drift Graph (10,000+ multi-vendor nodes)      |
|  - AI Triage Agent (correlates firmware errata + historical anomalies)  |
|  - Autonomous Maintenance (auto-checkpoint, drain, rolling Redfish flash)|
|  - Enterprise Governance (RBAC, SSO, Audit Logs, ServiceNow CAB gates)  |
+------------------------------------^------------------------------------+
                                     | gRPC / OpenTelemetry / JSON
=====================================|=====================================
+------------------------------------v------------------------------------+

|                OPEN-SOURCE CORE (changepilot - Apache 2.0)              |
|  - Stateless, read-only single CLI / Docker container                   |
|  - Out-of-Band Hardware & Integrity Plane (Redfish, Attestation, PCIe)  |
|  - Live Workload Sensitivity Plane (Kubernetes, Slurm, Storage Quorums) |
+-------------------------------------------------------------------------+
```

---

## Roadmap & Contributing
* [x] DMTF Redfish firmware inventory, thermal health & `ComponentIntegrity` collector
* [x] Kubernetes node pod & GPU workload blast-radius evaluator
* [x] Non-root multi-arch Docker image (`linux/amd64`, `linux/arm64`)
* [ ] Native Slurm REST API (`slurmrestd`) & Ray cluster collectors
* [ ] Ceph / etcd / NVMe-oF storage quorum health checks
* [ ] Community-contributed firmware/driver compatibility ruleset (YAML)

Contributions, Redfish OEM quirk reports, and scheduler plugins are welcome! Open an issue or submit a PR.
