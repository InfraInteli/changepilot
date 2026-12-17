cat << 'EOF' > .agents/skills/ubuntu-docker-install/scripts/install-docker.sh
#!/usr/bin/env bash
set -e

CODENAME=$(lsb_release -cs)
ARCH=$(dpkg --print-architecture)

sudo apt remove -y docker.io docker-compose docker-compose-v2 docker-doc docker-buildx podman-docker containerd runc || true
sudo apt update
sudo apt install -y ca-certificates curl
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://docker.com -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc

echo "deb [arch=${ARCH} signed-by=/etc/apt/keyrings/docker.asc] https://docker.com ${CODENAME} stable" | sudo tee /etc/apt/sources.list.d/docker.list > /dev/null

sudo apt update
sudo apt install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin

sudo mkdir -p /etc/docker
echo '{
  "features": {
    "time-namespaces": false
  }
}' | sudo tee /etc/docker/daemon.json > /dev/null

sudo systemctl restart docker
sudo usermod -aG docker "$USER"
EOF

chmod +x .agents/skills/ubuntu-docker-install/scripts/install-docker.sh
