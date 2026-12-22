import os
from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI(title="Dell PowerEdge XE9680 Mock iDRAC Redfish")

STATE = {
    "server_id": os.getenv("SERVER_ID", "xe9680-node-01"),
    "service_tag": os.getenv("SERVICE_TAG", "XE9680-SIM01"),
    "model": "PowerEdge XE9680",
    "power_state": "On",
    "system_health": "OK",
    "bmc_health": "OK",
    "bios_version": "2.4.2",
    "idrac_version": "1.20.10.50",
    "nic_fw": "28.39.1002",
    "gpu_vbios": "96.00.89.00.01",
    "gpu_health": "OK",
    "gpu_ecc_errors": 0,
    "zombie_job": os.getenv("INJECT_ZOMBIE_JOB", "false").lower() == "true",
}


class SimStateUpdate(BaseModel):
    bios_version: str | None = None
    nic_fw: str | None = None
    gpu_vbios: str | None = None
    system_health: str | None = None
    gpu_health: str | None = None
    gpu_ecc_errors: int | None = None
    zombie_job: bool | None = None


@app.get("/redfish/v1")
def root():
    return {
        "@odata.id": "/redfish/v1",
        "Name": "Root Service",
        "RedfishVersion": "1.19.0",
        "Systems": {"@odata.id": "/redfish/v1/Systems"},
        "Managers": {"@odata.id": "/redfish/v1/Managers"},
        "UpdateService": {"@odata.id": "/redfish/v1/UpdateService"},
        "TaskService": {"@odata.id": "/redfish/v1/TaskService"},
    }


@app.get("/redfish/v1/Systems/System.Embedded.1")
def get_system():
    return {
        "Id": "System.Embedded.1",
        "HostName": STATE["server_id"],
        "Model": STATE["model"],
        "SKU": STATE["service_tag"],
        "PowerState": STATE["power_state"],
        "BiosVersion": STATE["bios_version"],
        "Status": {"State": "Enabled", "Health": STATE["system_health"]},
        "Processors": {"@odata.id": "/redfish/v1/Systems/System.Embedded.1/Processors"},
    }


@app.get("/redfish/v1/Systems/System.Embedded.1/Processors")
def get_processors():
    members = [
        {"@odata.id": "/redfish/v1/Systems/System.Embedded.1/Processors/CPU.Socket.1"},
        {"@odata.id": "/redfish/v1/Systems/System.Embedded.1/Processors/CPU.Socket.2"},
    ]
    for i in range(1, 9):
        members.append({"@odata.id": f"/redfish/v1/Systems/System.Embedded.1/Processors/GPU.Slot.{i}"})
    return {"Members": members}


@app.get("/redfish/v1/Systems/System.Embedded.1/Processors/GPU.Slot.{slot_id}")
def get_gpu(slot_id: int):
    is_target = slot_id == 1
    health = STATE["gpu_health"] if is_target else "OK"
    ecc = STATE["gpu_ecc_errors"] if is_target else 0
    return {
        "Id": f"GPU.Slot.{slot_id}",
        "Name": "NVIDIA H100 80GB HBM3",
        "ProcessorType": "GPU",
        "Manufacturer": "NVIDIA",
        "Model": "H100-SXM5-80GB",
        "FirmwareVersion": STATE["gpu_vbios"],
        "Status": {"State": "Enabled", "Health": health},
        "Oem": {"Dell": {"ECCUnconfiguredErrorCount": ecc, "NVSwitchLink": "Up"}},
    }


@app.get("/redfish/v1/UpdateService/FirmwareInventory")
def get_firmware_inventory():
    items = [
        {"Id": "BIOS", "Version": STATE["bios_version"], "Status": {"Health": "OK"}},
        {"Id": "iDRAC", "Version": STATE["idrac_version"], "Status": {"Health": STATE["bmc_health"]}},
        {"Id": "NIC.Slot.1", "Version": STATE["nic_fw"], "Status": {"Health": "OK"}},
    ]
    for i in range(1, 9):
        items.append({"Id": f"GPU.Slot.{i}.VBIOS", "Version": STATE["gpu_vbios"], "Status": {"Health": "OK"}})
    return {"Members": items}


@app.get("/redfish/v1/TaskService/Tasks")
def get_tasks():
    if STATE["zombie_job"]:
        return {
            "Members": [
                {
                    "Id": "JID_9041120",
                    "Name": "Firmware Update: HGX H100 Baseboard",
                    "TaskState": "Running",
                    "PercentComplete": 24,
                }
            ]
        }
    return {"Members": []}


@app.post("/sim/state")
def update_sim_state(payload: SimStateUpdate):
    for k, v in payload.model_dump(exclude_none=True).items():
        STATE[k] = v
    return {"status": "updated", "state": STATE}
