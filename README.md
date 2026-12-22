# `changepilot` 🛡️⚡

[![License](https://shields.io)](https://opensource.org)
[![Container](https://shields.io)](https://github.com)
[![Standards](https://shields.io)](#)
[![Workloads](https://shields.io)](#)

**Workload-Aware Infrastructure Risk Engine for Bare-Metal, Cloud & AI Datacenters**

`changepilot` is a vendor-neutral, read-only telemetry engine and digital-twin testbed by **[InfraInteli](https://github.com)** that correlates **out-of-band hardware state** (DMTF Redfish BMC, GPU VBIOS, job queues), **in-band OS telemetry** (PCIe Gen5 link negotiation, NVIDIA driver & ECC health), and **live workload sensitivity** (Kubernetes `PodDisruptionBudgets` and cluster quorum) *before* you drain or reboot a server.

---

## The Problem: Hardware Tools Don't See Workloads; Workload Tools Don't See Hardware

In modern bare-metal and AI clusters, OEM tools validate hardware health well, while operators check workload state in separate consoles—leaving a manual gap that leads to broken quorums, silent PCIe/NVLink degradations, or aborted maintenance windows.

| Solution Category | Multi-Vendor Hardware (Redfish / OS) | Modern Workloads (K8s / PDB Quorum) | Pre/Post-Flight Cross-Layer Gate | The Core Blind Spot |
|---|---|---|---|---|
| **OEM Lifecycle Tools** *(Dell OME, HPE OneView)* | ❌ Single-vendor only | ❌ Hypervisors only | ❌ Assumes OEM bundle is safe | Blind to bare-metal K8s, AI jobs, and OS driver/PCIe regressions. |
| **AI Cluster Managers** *(NVIDIA BCM)* | ⚠️ NVIDIA-centric | ✅ Slurm & K8s aware | ❌ Imperative flashing only | Executes reboots on command; lacks pre-flight quorum gating. |
| **AIOps / ITSM Risk** *(ServiceNow, IBM AIOps)* | ❌ No BMC / Redfish visibility | ❌ Static CMDB data only | ⚠️ Ticket history, not telemetry | Guesses risk from old tickets instead of live hardware state. |
| **APM / Observability** *(Datadog, Dynatrace)* | ❌ Stops at OS layer | ✅ Deep app & K8s maps | ❌ No BIOS / NIC / GPU awareness | Sees running workloads, but is blind to out-of-band firmware. |
| **`changepilot`** | ✅ **Vendor-neutral Redfish + OS** | ✅ **Live K8s & PDB quorum state** | ✅ **Automated pre/post-flight gate** | **Unifies out-of-band BMC, in-band OS, and workload quorum.** |

---

## Repository Architecture

```text
changepilot/
├── telemetry/                          # Hardware-agnostic pre/post-flight telemetry & audit engine
│   ├── audit.py                        # Correlates Redfish BMC + SSH OS + Kubernetes PDB quorum
│   ├── inventory.yaml                  # Single source of truth for simulator or physical servers
│   ├── Dockerfile                      # Containerized telemetry runner
│   └── requirements.txt
├── server-sim/                         # Hardware Digital Twin Skills
│   └── Dell_PowerEdge_XE9680/          # Simulated 8x NVIDIA H100 SXM5 server (Redfish + Ubuntu OS)
│       ├── sim_ctl.py                  # Spins up 1 or N simulated servers from inventory.yaml
│       ├── docker-compose.yml
│       ├── mock_idrac/                 # FastAPI Redfish BMC emulator + fault-injection API
│       └── mock_os/                    # Ubuntu SSH host with mock lspci, ethtool, & nvidia-smi
├── k3d-deploy/                         # Reproducible multi-node Kubernetes workload & PDB testbed
│   ├── workload.yaml                   # 3-replica distributed workload + PodDisruptionBudget
│   └── deploy.sh                       # Maps k3d worker nodes to inventory.yaml server_ids
└── ai-agency/                          # (Upcoming) Agentic triage & rolling remediation planner
```

---

## What It Catches in Seconds (3-Node XE9680 + Kubernetes Quorum Demo)

When `xe9680-node-01` is drained for firmware maintenance, `changepilot` automatically detects that `xe9680-node-02` and `xe9680-node-03` are **quorum-blocked** (`disruptionsAllowed=0`)—even though every hardware sensor reports `PASS`:

```text
                                           ChangePilot Audit Report — xe9680-node-01
┏━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Layer             ┃ Validation Gate               ┃ Status ┃ Telemetry Detail                                               ┃
┡━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ Out-of-Band (BMC) │ System & BIOS Health          │  PASS  │ PowerEdge XE9680 (XE9680-SIM01) | BIOS 2.4.2 | Health: OK      │
│ Out-of-Band (BMC) │ GPU Inventory (8x GPUs)       │  PASS  │ All 8 GPUs OK | VBIOS: 96.00.89.00.01                          │
│ Out-of-Band (BMC) │ BMC Job Queue Readiness       │  PASS  │ No active or stuck BMC jobs                                    │
│ In-Band (OS)      │ PCIe Link Negotiation         │  PASS  │ All PCIe devices running at full LnkCap speed/width            │
│ In-Band (OS)      │ NVIDIA Driver & ECC (8x GPUs) │  PASS  │ Driver 550.90.07 | VBIOS 96.00.89.00.01 | 0 ECC errors         │
│ Workload (K8s)    │ Drain & Quorum Gate           │  PASS  │ Node 'k3d-changepilot-lab-agent-0' is cordoned & drained —     │
│                   │                               │        │ safe for firmware reboot                                       │
└───────────────────┴───────────────────────────────┴────────┴────────────────────────────────────────────────────────────────┘
                                           ChangePilot Audit Report — xe9680-node-02
┏━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Layer             ┃ Validation Gate               ┃ Status ┃ Telemetry Detail                                               ┃
┡━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ Out-of-Band (BMC) │ System & BIOS Health          │  PASS  │ PowerEdge XE9680 (XE9680-SIM02) | BIOS 2.4.2 | Health: OK      │
│ Out-of-Band (BMC) │ GPU Inventory (8x GPUs)       │  PASS  │ All 8 GPUs OK | VBIOS: 96.00.89.00.01                          │
│ Out-of-Band (BMC) │ BMC Job Queue Readiness       │  PASS  │ No active or stuck BMC jobs                                    │
│ In-Band (OS)      │ PCIe Link Negotiation         │  PASS  │ All PCIe devices running at full LnkCap speed/width            │
│ In-Band (OS)      │ NVIDIA Driver & ECC (8x GPUs) │  PASS  │ Driver 550.90.07 | VBIOS 96.00.89.00.01 | 0 ECC errors         │
│ Workload (K8s)    │ Drain & Quorum Gate           │  FAIL  │ QUORUM BLOCKED on 'k3d-changepilot-lab-agent-1':               │
│                   │                               │        │ inference-cluster-8468485dbc-b5j75 blocked by PDB              │
│                   │                               │        │ 'inference-cluster-pdb' (2/2 healthy, disruptionsAllowed=0)    │
└───────────────────┴───────────────────────────────┴────────┴────────────────────────────────────────────────────────────────┘
```

---

## Quickstart: Run the Multi-Node Simulator + Kubernetes Lab

### 1. Set Up Python Environment
```bash
git clone https://github.com
cd changepilot

python3 -m venv .venv
source .venv/bin/activate
pip install -r telemetry/requirements.txt
```

### 2. Start Simulated Dell PowerEdge XE9680 Servers
Spin up all servers defined in `telemetry/inventory.yaml`:
```bash
(cd server-sim/Dell_PowerEdge_XE9680 && python sim_ctl.py up)
```

### 3. Deploy the 3-Node Kubernetes Workload (`k3d`)
```bash
k3d cluster create changepilot-lab --agents 3
./k3d-deploy/deploy.sh
```

### 4. Run the ChangePilot Pre/Post-Flight Audit
```bash
# Terminal table report:
(cd telemetry && python audit.py --inventory inventory.yaml)

# Structured JSON output for CI/CD gates (exits with code 1 if any server is BLOCKED):
(cd telemetry && python audit.py --inventory inventory.yaml --json)
```

### 5. Run via Docker Against Live Hardware
Mount your production `inventory.yaml` and `kubeconfig` into the containerized telemetry runner:
```bash
docker run --rm \
  --network host \
  -v $(pwd)/telemetry/inventory.yaml:/app/inventory.yaml:ro \
  -v ~/.kube/config:/root/.kube/config:ro \
  ghcr.io/infrainteli/changepilot-telemetry:latest
```

---

## Architecture: Open-Core + AI Agency

```text
+-------------------------------------------------------------------------+

|               COMMERCIAL LAYER (InfraInteli AI Agency)                  |
|  - Autonomous Rolling Maintenance Planner (batching & drain sequencing) |
|  - AI Triage Agent (correlates firmware errata + post-flash anomalies)  |
|  - Enterprise Governance (RBAC, Audit Trails, ServiceNow CAB gates)     |
+------------------------------------^------------------------------------+
                                     | JSON / OpenTelemetry
=====================================|=====================================
+------------------------------------v------------------------------------+

|                OPEN-SOURCE CORE (changepilot - Apache 2.0)              |
|  - Hardware-agnostic Telemetry Engine (Redfish BMC + SSH OS + K8s PDB)  |
|  - Multi-Node Hardware Digital Twins (Dell PowerEdge XE9680 + k3d)      |
+-------------------------------------------------------------------------+
```

---

## Roadmap & Contributing
* [x] DMTF Redfish BMC, GPU inventory, and stuck job-queue collector
* [x] In-band Linux PCIe Gen5 link speed/width (`LnkCap` vs `LnkSta`) & NVIDIA ECC validation
* [x] Kubernetes `PodDisruptionBudget` quorum safety gate
* [x] Multi-node Dell PowerEdge XE9680 digital twin (`server-sim/`)
* [ ] NVIDIA NVLink fabric state verification (`nvidia-smi nvlink -s`)
* [ ] `ai-agency/` autonomous batch planner & remediation orchestrator

