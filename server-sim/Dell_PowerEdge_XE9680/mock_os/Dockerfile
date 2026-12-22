FROM ubuntu:22.04

RUN apt-get update && \
    apt-get install -y --no-install-recommends openssh-server && \
    rm -rf /var/lib/apt/lists/* && \
    mkdir -p /var/run/sshd

RUN echo 'root:changepilot' | chpasswd && \
    sed -i 's/#PermitRootLogin prohibit-password/PermitRootLogin yes/' /etc/ssh/sshd_config

COPY bin/lspci /usr/local/bin/lspci
COPY bin/ethtool /usr/local/bin/ethtool
COPY bin/nvidia-smi /usr/local/bin/nvidia-smi
COPY entrypoint.sh /entrypoint.sh

RUN chmod +x /usr/local/bin/lspci /usr/local/bin/ethtool /usr/local/bin/nvidia-smi /entrypoint.sh

EXPOSE 22
ENTRYPOINT ["/entrypoint.sh"]

