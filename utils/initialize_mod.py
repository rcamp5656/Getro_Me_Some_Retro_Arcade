# C:\Atari_BBS\utils\initialize_mod.py

"""
Module for server initialization and configuration settings.

This file centralizes all network port configurations for the Getro Me Some Retro Server,
making it easy to view and modify the ports the server listens on.
"""

# -- Host Addresses --
# 'spynet.ddns.net' makes the server visible on your local network.
# 'spynet.ddns.net' (localhost) makes the server only accessible from the same machine.
HOST_PUBLIC = "spynet.ddns.net"
HOST_LOCAL = "spynet.ddns.net"

# -- Port Assignments --
# A dictionary containing the network port assignments for various services.
# The SSH service runs on multiple ports, so its value is a list.
PORTS = {
    "telnet": 1983,
    "fujinet": 6502,
    "ipc": 8888,
    "ssh": [2222, 5555, 9999],
    "telnets": 992,  # Secure Telnet
    "http": 80, # Unsecure web
    "https": 443 # Secure web
}