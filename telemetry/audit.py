import argparse
import re
import yaml
import requests
import urllib3
import paramiko
from requests.auth import HTTPBasicAuth
from rich.console import Console
from rich.table import Table
from kubernetes import client, config

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
console = Console()


class ChangePilotAuditor:
    def __init__(self, target: dict):
        self.target = target
        self.server_id = target["server_id"]
        self.bmc_url = target["bmc_url"].rstrip("/")
        self.auth = HTTPBasicAuth(target["bmc_user"], target["bmc_pass"])
        self.verify_ssl = target.get("bmc_verify_ssl", False)
        self.results = []

    def record(self, layer: str, gate: str, status: str, detail: str):
        self.results.append((layer, gate, status, detail))

    def _bmc_get(self, path: str) -> dict:
        resp = requests.get(
            f"{self.bmc_url}{path}",
            auth=self.auth,
            verify=self.verify_ssl,
            timeout=10,
        )
        resp.raise_for_status()
        return resp.json()

    def check_redfish(self):
        try:
            sys_data = self._bmc_get("/redfish/v1/Systems/System.Embedded.1")
            sys_health = sys_data.get("Status", {}).get("Health", "Unknown")
            self.record(
                "Out-of-Band (BMC)",
                "System & BIOS Health",
                "PASS" if sys_health == "OK" else "FAIL",
                f"{sys_data.get('Model')} ({sys_data.get('SKU', 'N/A')}) | BIOS {sys_data.get('BiosVersion')} | Health: {sys_health}",
            )

            procs = self._bmc_get("/redfish/v1/Systems/System.Embedded.1/Processors").get("Members", [])
            gpu_members = [m["@odata.id"] for m in procs if "GPU" in m["@odata.id"]]

            if gpu_members:
                unhealthy_gpus = []
                vbios_set = set()
                for gpu_uri in gpu_members:
                    g = self._bmc_get(gpu_uri)
                    vbios_set.add(g.get("FirmwareVersion", "Unknown"))
                    if g.get("Status", {}).get("Health") != "OK":
                        unhealthy_gpus.append(g.get("Id"))

                self.record(
                    "Out-of-Band (BMC)",
                    f"GPU Inventory ({len(gpu_members)}x GPUs)",
                    "FAIL" if unhealthy_gpus else "PASS",
                    f"Degraded GPUs: {unhealthy_gpus}"
                    if unhealthy_gpus
                    else f"All {len(gpu_members)} GPUs OK | VBIOS: {', '.join(vbios_set)}",
                )

            tasks = self._bmc_get("/redfish/v1/TaskService/Tasks").get("Members", [])
            active_tasks = []
            for t in tasks:
                task_obj = t if "TaskState" in t else self._bmc_get(t["@odata.id"])
                if task_obj.get("TaskState") in ("Running", "Pending", "Starting"):
                    active_tasks.append(f"{task_obj.get('Id')} ({task_obj.get('PercentComplete', 0)}%)")

            self.record(
                "Out-of-Band (BMC)",
                "BMC Job Queue Readiness",
                "FAIL" if active_tasks else "PASS",
                f"Active/Stuck BMC jobs: {', '.join(active_tasks)}"
                if active_tasks
                else "No active or stuck BMC jobs",
            )
        except Exception as exc:
            self.record("Out-of-Band (BMC)", "Redfish Connectivity", "FAIL", str(exc))

    def check_inband_os(self):
        ssh = paramiko.SSHClient()
        ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        try:
            ssh.connect(
                self.target["os_host"],
                port=self.target.get("os_port", 22),
                username=self.target["os_user"],
                password=self.target["os_pass"],
                timeout=10,
            )

            _, out_pci, _ = ssh.exec_command("lspci -vv 2>/dev/null | grep -E '^[0-9a-f]{2}:|LnkCap:|LnkSta:'")
            pci_lines = out_pci.read().decode().splitlines()
            downgrades = []
            current_dev = "Unknown"
            cap_speed = cap_width = None

            for line in pci_lines:
                if not line.startswith((" ", "\t")):
                    current_dev = line.split()[0]
                    cap_speed = cap_width = None
                elif "LnkCap:" in line:
                    m = re.search(r"Speed\s+([^,]+),\s+Width\s+(\S+)", line)
                    if m:
                        cap_speed, cap_width = m.group(1), m.group(2)
                elif "LnkSta:" in line and cap_speed and cap_width:
                    m = re.search(r"Speed\s+([^(,]+).*Width\s+([^(,\s]+)", line)
                    if m:
                        sta_speed, sta_width = m.group(1).strip(), m.group(2).strip()
                        if sta_speed != cap_speed or sta_width != cap_width:
                            downgrades.append(f"{current_dev} ({sta_speed} {sta_width} < {cap_speed} {cap_width})")

            self.record(
                "In-Band (OS)",
                "PCIe Link Negotiation",
                "FAIL" if downgrades else "PASS",
                f"Downgraded: {', '.join(downgrades)}"
                if downgrades
                else "All PCIe devices running at full LnkCap speed/width",
            )

            _, out_gpu, _ = ssh.exec_command(
                "command -v nvidia-smi >/dev/null && nvidia-smi --query-gpu=index,driver_version,vbios_version,ecc.errors.uncorrected.volatile.total --format=csv,noheader"
            )
            gpu_rows = [r.strip() for r in out_gpu.read().decode().splitlines() if r.strip()]
            if gpu_rows:
                ecc_faults = []
                drivers = set()
                vbios = set()
                for row in gpu_rows:
                    idx, drv, vb, ecc = [c.strip() for c in row.split(",")]
                    drivers.add(drv)
                    vbios.add(vb)
                    if ecc.isdigit() and int(ecc) > 0:
                        ecc_faults.append(f"GPU{idx}:{ecc}")

                self.record(
                    "In-Band (OS)",
                    f"NVIDIA Driver & ECC ({len(gpu_rows)}x GPUs)",
                    "FAIL" if ecc_faults else "PASS",
                    f"Uncorrected ECC errors: {', '.join(ecc_faults)}"
                    if ecc_faults
                    else f"Driver {', '.join(drivers)} | VBIOS {', '.join(vbios)} | 0 ECC errors",
                )
        except Exception as exc:
            self.record("In-Band (OS)", "SSH Telemetry Check", "FAIL", str(exc))
        finally:
            ssh.close()

    def check_kubernetes_workload(self):
        try:
            config.load_kube_config()
            v1 = client.CoreV1Api()
            nodes = v1.list_node(label_selector=f"hardware.changepilot.io/server-id={self.server_id}").items
            if not nodes:
                self.record(
                    "Workload (K8s)",
                    "Node Mapping",
                    "WARN",
                    f"No K8s node labeled hardware.changepilot.io/server-id={self.server_id}",
                )
                return

            node_name = nodes[0].metadata.name
            pods = v1.list_pod_for_all_namespaces(field_selector=f"spec.nodeName={node_name}").items
            workload_pods = [p.metadata.name for p in pods if p.metadata.namespace != "kube-system"]

            self.record(
                "Workload (K8s)",
                "Drain & Quorum Gate",
                "WARN" if workload_pods else "PASS",
                f"Node '{node_name}' has {len(workload_pods)} active workload pod(s): {workload_pods}"
                if workload_pods
                else f"Node '{node_name}' is drained and ready for maintenance",
            )
        except Exception as exc:
            self.record("Workload (K8s)", "Kubernetes Check", "WARN", f"Skipped ({exc})")

    def run_all(self):
        self.check_redfish()
        self.check_inband_os()
        self.check_kubernetes_workload()

        table = Table(title=f"ChangePilot Audit Report — {self.server_id}")
        table.add_column("Layer", style="cyan", no_wrap=True)
        table.add_column("Validation Gate", style="bold")
        table.add_column("Status", justify="center")
        table.add_column("Telemetry Detail")

        for layer, gate, status, detail in self.results:
            color = {"PASS": "green", "WARN": "yellow", "FAIL": "red"}[status]
            table.add_row(layer, gate, f"[{color}]{status}[/{color}]", detail)

        console.print(table)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="ChangePilot Workload-Aware Hardware Audit")
    parser.add_argument("--inventory", default="inventory.yaml", help="Path to inventory YAML")
    args = parser.parse_args()

    with open(args.inventory, "r") as f:
        inv = yaml.safe_load(f)

    for srv in inv.get("servers", []):
        auditor = ChangePilotAuditor(srv)
        auditor.run_all()
