import argparse
import os
import subprocess
from urllib.parse import urlparse
import yaml

def main():
    parser = argparse.ArgumentParser(description="Manage simulated XE9680 nodes from inventory.yaml")
    parser.add_argument("action", choices=["up", "down"], help="Spin up or tear down simulated servers")
    parser.add_argument("--inventory", default="../../telemetry/inventory.yaml", help="Path to inventory.yaml")
    args = parser.parse_args()

    with open(args.inventory, "r") as f:
        servers = yaml.safe_load(f).get("servers", [])

    for idx, srv in enumerate(servers, start=1):
        server_id = srv["server_id"]
        bmc_port = str(urlparse(srv["bmc_url"]).port or 8443)
        ssh_port = str(srv.get("os_port", 2222))

        env = os.environ.copy()
        env.update({
            "SERVER_ID": server_id,
            "SERVICE_TAG": f"XE9680-SIM{idx:02d}",
            "BMC_PORT": bmc_port,
            "SSH_PORT": ssh_port,
        })

        if args.action == "up":
            print(f"[+] Starting {server_id} (BMC :{bmc_port}, SSH :{ssh_port})...")
            subprocess.run(
                ["docker", "compose", "-p", server_id, "up", "-d", "--build"],
                env=env,
                check=True,
            )
        else:
            print(f"[-] Stopping {server_id}...")
            subprocess.run(
                ["docker", "compose", "-p", server_id, "down"],
                env=env,
                check=True,
            )

if __name__ == "__main__":
    main()
