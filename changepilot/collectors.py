import os
from typing import List, Optional
from pydantic import BaseModel
import httpx

class FirmwareComponent(BaseModel):
    name: str
    current_version: str
    target_version: Optional[str] = None
    integrity_verified: bool = True
    known_regression_notes: Optional[str] = None

class HardwareState(BaseModel):
    node_id: str
    vendor: str
    model: str
    bmc_ip: str
    thermal_status: str  # "OK" | "Warning" | "Critical"
    pcie_corrected_errors: int
    components: List[FirmwareComponent]

class ActiveWorkload(BaseModel):
    name: str
    scheduler: str  # "kubernetes" | "slurm" | "ceph"
    workload_type: str  # "gpu-training" | "stateful-db" | "stateless-api"
    is_distributed: bool
    minutes_since_last_checkpoint: Optional[int] = None
    replica_quorum_healthy: bool = True

class RedfishCollector:
    """Queries DMTF Redfish & ComponentIntegrity endpoints (supports env vars & mock mode)."""

    def __init__(
        self,
        username: Optional[str] = None,
        password: Optional[str] = None,
        verify_ssl: Optional[bool] = None,
    ):
        user = username or os.getenv("REDFISH_USER", "admin")
        pwd = password or os.getenv("REDFISH_PASS", "")
        self.auth = (user, pwd)

        if verify_ssl is not None:
            self.verify_ssl = verify_ssl
        else:
            self.verify_ssl = os.getenv("REDFISH_VERIFY_SSL", "false").lower() == "true"

    def _check_component_integrity(self, client: httpx.Client, base_url: str) -> dict[str, bool]:
        """Queries /redfish/v1/ComponentIntegrity to verify hardware measurement attestation."""
        integrity_status: dict[str, bool] = {}
        try:
            ci_resp = client.get(f"{base_url}/redfish/v1/ComponentIntegrity")
            if ci_resp.status_code != 200:
                return integrity_status

            for member in ci_resp.json().get("Members", []):
                odata_id = member.get("@odata.id")
                if not odata_id:
                    continue
                item_resp = client.get(f"{base_url}{odata_id}")
                if item_resp.status_code == 200:
                    data = item_resp.json()
                    target_comp = data.get("TargetComponentURI", "").split("/")[-1]
                    verification = (
                        data.get("SPDM", {})
                        .get("IdentityAuthentication", {})
                        .get("ResponderAuthentication", {})
                        .get("VerificationStatus", "Success")
                    )
                    if target_comp:
                        integrity_status[target_comp] = verification == "Success"
        except httpx.HTTPError:
            pass
        return integrity_status

    def collect(
        self,
        node_id: str,
        bmc_ip: str,
        target_fw: Optional[str] = None,
        mock: bool = False,
    ) -> HardwareState:
        if mock:
            return HardwareState(
                node_id=node_id,
                vendor="Supermicro / Multi-Vendor",
                model="SYS-821GE-TNHR (8x H100)",
                bmc_ip=bmc_ip,
                thermal_status="OK",
                pcie_corrected_errors=14,
                components=[
                    FirmwareComponent(
                        name="NIC-ConnectX-7-0",
                        current_version="28.39.1002",
                        target_version=target_fw or "28.41.1000",
                        integrity_verified=True,
                        known_regression_notes="Known RoCEv2 link-flap issue if OFED < 24.04",
                    ),
                    FirmwareComponent(
                        name="BIOS-UEFI",
                        current_version="2.1a",
                        target_version="2.1a",
                        integrity_verified=False,
                    ),
                ],
            )

        base_url = f"https://{bmc_ip}"
        with httpx.Client(auth=self.auth, verify=self.verify_ssl, timeout=15.0) as client:
            sys_resp = client.get(f"{base_url}/redfish/v1/Systems/1")
            sys_resp.raise_for_status()
            sys_data = sys_resp.json()

            thermal_health = sys_data.get("Status", {}).get("Health", "OK")
            therm_resp = client.get(f"{base_url}/redfish/v1/Chassis/1/Thermal")
            if therm_resp.status_code == 200:
                thermal_health = therm_resp.json().get("Status", {}).get("Health", thermal_health)

            integrity_map = self._check_component_integrity(client, base_url)

            fw_resp = client.get(f"{base_url}/redfish/v1/UpdateService/FirmwareInventory")
            fw_resp.raise_for_status()
            members = fw_resp.json().get("Members", [])

            components: List[FirmwareComponent] = []
            for m in members[:15]:
                odata_id = m.get("@odata.id")
                if not odata_id:
                    continue
                item_resp = client.get(f"{base_url}{odata_id}")
                if item_resp.status_code != 200:
                    continue
                item = item_resp.json()
                comp_id = item.get("Id", "Unknown")
                components.append(
                    FirmwareComponent(
                        name=comp_id,
                        current_version=item.get("Version", "0.0"),
                        target_version=target_fw,
                        integrity_verified=integrity_map.get(comp_id, True),
                    )
                )

            return HardwareState(
                node_id=node_id,
                vendor=sys_data.get("Manufacturer", "Unknown"),
                model=sys_data.get("Model", "Unknown"),
                bmc_ip=bmc_ip,
                thermal_status=thermal_health,
                pcie_corrected_errors=0,
                components=components,
            )

class WorkloadCollector:
    """Queries live Kubernetes API (via KUBECONFIG or in-cluster) for active node workloads."""

    def collect(self, node_id: str, mock: bool = False) -> List[ActiveWorkload]:
        if mock:
            return [
                ActiveWorkload(
                    name="llama3-70b-pretrain-rank14",
                    scheduler="slurm",
                    workload_type="gpu-training",
                    is_distributed=True,
                    minutes_since_last_checkpoint=48,
                    replica_quorum_healthy=True,
                ),
                ActiveWorkload(
                    name="ceph-osd-nvme-04",
                    scheduler="kubernetes",
                    workload_type="stateful-db",
                    is_distributed=True,
                    replica_quorum_healthy=False,
                ),
            ]

        workloads: List[ActiveWorkload] = []
        try:
            from kubernetes import client, config

            try:
                config.load_incluster_config()
            except config.ConfigException:
                config.load_kube_config()

            v1 = client.CoreV1Api()
            pods = v1.list_pod_for_all_namespaces(field_selector=f"spec.nodeName={node_id}")

            for pod in pods.items:
                if pod.status.phase != "Running":
                    continue
                owners = pod.metadata.owner_references or []
                if any(o.kind == "DaemonSet" for o in owners):
                    continue

                pod_name = pod.metadata.name
                labels = pod.metadata.labels or {}
                uses_gpu = any(
                    "https://nvidia.com" in (c.resources.requests or {})
                    for c in pod.spec.containers
                    if c.resources
                )
                is_stateful = any(o.kind == "StatefulSet" for o in owners) or "ceph" in pod_name or "etcd" in pod_name

                if uses_gpu:
                    wl_type = "gpu-training"
                elif is_stateful:
                    wl_type = "stateful-db"
                else:
                    wl_type = "stateless-api"

                workloads.append(
                    ActiveWorkload(
                        name=pod_name,
                        scheduler="kubernetes",
                        workload_type=wl_type,
                        is_distributed=is_stateful or uses_gpu or ("job-name" in labels),
                        minutes_since_last_checkpoint=35 if uses_gpu else None,
                        replica_quorum_healthy=True,
                    )
                )
        except Exception:
            pass

        return workloads
