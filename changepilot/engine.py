from typing import List
from pydantic import BaseModel
from .collectors import HardwareState, ActiveWorkload

class RiskFinding(BaseModel):
    severity: str  # "CRITICAL" | "HIGH" | "MEDIUM"
    layer: str     # "HARDWARE" | "INTEGRITY" | "FIRMWARE" | "WORKLOAD"
    message: str
    recommendation: str

class RiskReport(BaseModel):
    node_id: str
    action: str
    score: int          # 0 (Safe) -> 100 (Do Not Touch)
    decision: str       # "SAFE" | "CAUTION" | "BLOCK"
    findings: List[RiskFinding]

class RiskEngine:
    """Deterministic pre-flight risk correlation engine."""

    def evaluate(self, action: str, hw: HardwareState, workloads: List[ActiveWorkload]) -> RiskReport:
        score = 0
        findings: List[RiskFinding] = []

        if hw.thermal_status != "OK":
            score += 25
            findings.append(RiskFinding(
                severity="HIGH",
                layer="HARDWARE",
                message=f"Thermal health is '{hw.thermal_status}'; reboot/flash risks thermal trip.",
                recommendation="Resolve data hall airflow or fan fault before maintenance.",
            ))

        if hw.pcie_corrected_errors > 10:
            score += 15
            findings.append(RiskFinding(
                severity="MEDIUM",
                layer="HARDWARE",
                message=f"Elevated PCIe corrected errors ({hw.pcie_corrected_errors}) detected prior to {action}.",
                recommendation="Inspect PCIe riser/GPU seating; firmware reset may trigger uncorrectable error.",
            ))

        for comp in hw.components:
            if not comp.integrity_verified:
                score += 30
                findings.append(RiskFinding(
                    severity="CRITICAL",
                    layer="INTEGRITY",
                    message=f"Hardware measurement mismatch on {comp.name} (v{comp.current_version}).",
                    recommendation="Verify cryptographic firmware integrity before applying updates.",
                ))
            if comp.known_regression_notes and comp.target_version:
                score += 25
                findings.append(RiskFinding(
                    severity="HIGH",
                    layer="FIRMWARE",
                    message=f"{comp.name} -> v{comp.target_version}: {comp.known_regression_notes}",
                    recommendation="Validate host OFED/kernel driver baseline prior to flashing.",
                ))

        for wl in workloads:
            if wl.workload_type == "gpu-training" and wl.is_distributed:
                mins = wl.minutes_since_last_checkpoint or 0
                if mins > 30:
                    score += 40
                    findings.append(RiskFinding(
                        severity="CRITICAL",
                        layer="WORKLOAD",
                        message=f"Distributed GPU job '{wl.name}' ({wl.scheduler}) has {mins}m unsaved progress.",
                        recommendation="Trigger Slurm/PyTorch checkpoint and graceful drain before reboot.",
                    ))
            if not wl.replica_quorum_healthy:
                score += 45
                findings.append(RiskFinding(
                    severity="CRITICAL",
                    layer="WORKLOAD",
                    message=f"Stateful workload '{wl.name}' has degraded replica quorum.",
                    recommendation="Do NOT reboot node until storage/DB cluster finishes rebalancing.",
                ))

        score = min(score, 100)
        decision = "BLOCK" if score >= 60 else ("CAUTION" if score >= 25 else "SAFE")

        return RiskReport(
            node_id=hw.node_id,
            action=action,
            score=score,
            decision=decision,
            findings=findings,
        )
