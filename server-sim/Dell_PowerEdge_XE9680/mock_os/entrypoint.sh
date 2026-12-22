#!/bin/bash
env | grep -E '^(SERVER_ID|DEGRADED_PCIE|DEGRADED_GPU)=' > /etc/environment
exec /usr/sbin/sshd -D

