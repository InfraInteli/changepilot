#!/bin/bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
INVENTORY_FILE="${SCRIPT_DIR}/../telemetry/inventory.yaml"

echo "[1/4] Configuring control-plane taint..."
kubectl taint nodes k3d-changepilot-lab-server-0 node-role.kubernetes.io/control-plane:NoSchedule --overwrite 2>/dev/null || true

echo "[2/4] Mapping k3d worker nodes to server_ids from inventory.yaml..."
WORKER_NODES=($(kubectl get nodes --no-headers | awk '$1 !~ /server-0/ {print $1}' | sort))
SERVER_IDS=($(python3 -c "import yaml; print(' '.join(s['server_id'] for s in yaml.safe_load(open('${INVENTORY_FILE}'))['servers']))"))

for i in "${!SERVER_IDS[@]}"; do
  if [[ -n "${WORKER_NODES[$i]:-}" ]]; then
    kubectl label node "${WORKER_NODES[$i]}" node-role.kubernetes.io/worker=worker --overwrite
    kubectl label node "${WORKER_NODES[$i]}" "hardware.changepilot.io/server-id=${SERVER_IDS[$i]}" --overwrite
    echo "  -> Mapped ${WORKER_NODES[$i]} => ${SERVER_IDS[$i]}"
  else
    echo "  [WARN] No available k3d worker node for ${SERVER_IDS[$i]}"
  fi
done

echo "[3/4] Deploying distributed workload & PodDisruptionBudget..."
kubectl apply -f "${SCRIPT_DIR}/workload.yaml"
kubectl rollout status deployment/inference-cluster --timeout=60s

echo "[4/4] Current Pod Placement across XE9680 Nodes:"
kubectl get pods -o wide
