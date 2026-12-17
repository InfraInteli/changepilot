---
name: ubuntu-docker-install
description: Install and configure Docker Engine and Docker Compose on Ubuntu VMs. Use when asked to install Docker, set up container runtime, or configure non-root Docker permissions.
---

# Ubuntu Docker Engine Installation

Follow these steps when asked to install Docker on an Ubuntu machine:

1. **Pre-flight Checks**:
   - Run `lsb_release -cs` and `dpkg --print-architecture` to verify the Ubuntu codename (e.g., `noble`) and CPU architecture (`amd64` or `arm64`).
   - Run `df -h /` to ensure adequate disk space is available on the VM before pulling container images.

2. **Confirm Before Executing**: Present the installation plan and ask for user confirmation before running `sudo` commands.

3. **Run Setup**: Execute `scripts/install-docker.sh` to:
   - Remove conflicting packages (`docker.io`, `podman-docker`, `containerd`, `runc`).
   - Add Docker's official GPG key to `/etc/apt/keyrings/docker.asc`.
   - Configure the stable `apt` source using the detected codename and architecture.
   - Install `docker-ce`, `docker-ce-cli`, `containerd.io`, `docker-buildx-plugin`, and `docker-compose-plugin`.

4. **Post-Install Verification**: Add the current user to the `docker` group and verify with `docker run hello-world`.
