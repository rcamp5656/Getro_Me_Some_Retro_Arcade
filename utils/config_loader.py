# --- File: utils/config_loader.py ---
import json
import os
import sys

CONFIG_FILE = "config.json"
CONFIG = {} # Will hold the loaded configuration

def get_input(prompt, default):
    """Helper function to get user input for settings with a default value."""
    response = input(f"{prompt} [Default: {default}]: ").strip()
    return response if response else default

def get_required_input(prompt):
    """Helper function to get a non-empty input from the user."""
    while True:
        response = input(f"{prompt}: ").strip()
        if response:
            return response
        print("This field cannot be empty. Please try again.")

def get_required_integer(prompt):
    """Helper function to get a non-empty, valid integer from the user."""
    while True:
        response = get_required_input(prompt)
        try:
            return int(response)
        except ValueError:
            print("Invalid input. Please enter a valid number.")

def get_required_integer_list(prompt):
    """Helper function to get a non-empty, comma-separated list of valid integers."""
    while True:
        response_str = get_required_input(prompt)
        items = [item.strip() for item in response_str.split(',')]
        try:
            return [int(item) for item in items]
        except ValueError:
            print("Invalid input. Please ensure all items are valid numbers separated by commas.")

def prompt_for_config():
    """Runs an interactive setup to create the config.json file."""
    print("--- First-Time Server Configuration ---")
    print("Please provide the settings for your server.")
    print("Port numbers and required filenames must be entered. Other settings have defaults.")
    
    config = {
        # Required Network Ports
        "TELNET_PORT": get_required_integer("Enter Telnet Port (e.g., 1983)"),
        "TELNETS_PORT": get_required_integer("Enter Secure TelnetS Port (e.g., 992)"),
        "SSH_PORTS": get_required_integer_list("Enter SSH Ports, comma-separated (e.g., 2222)"),
        "FUJINET_PORT": get_required_integer("Enter FujiNet Port (e.g., 6502)"),
        "HTTP_PORT": get_required_integer("Enter HTTP Web Port (e.g., 80)"),
        "HTTPS_PORT": get_required_integer("Enter HTTPS Web Port (e.g., 443)"),
        "IPC_PORT": get_required_integer("Enter IPC Port (e.g., 8888)"),
        "LOCK_PORT": get_required_integer("Enter Server Lock Port (e.g., 19833)"),
        
        # --- NEW PROMPT ADDED HERE ---
        "WEB_PROXY_TARGET_HOST": get_required_input("Enter default web proxy target host (e.g., spynet.ddns.net)"),

        # Other Network Settings with Defaults
        "IPC_HOST": get_input("IPC Host", "127.0.0.1"),

        # File Paths with Defaults
        "DB_FILE": get_input("Database Filename", "bbs.sqlite"),
        "FILE_DIR": get_input("File Storage Directory", "BBS_FILES"),
        "BAN_FILE": get_input("Banned IPs Filename", "banned_ips.txt"),
        
        # Required Security File Paths
        "SSH_HOST_KEY_FILE": get_required_input("Enter your SSH Host Key filename (e.g., ssh_host_key)"),
        "CERT_FILE": get_required_input("Enter your SSL Certificate filename (e.g., spynet.pem)"),
        "KEY_FILE": get_required_input("Enter your SSL Key filename (e.g., spynet.key)")
    }
    
    with open(CONFIG_FILE, 'w') as f:
        json.dump(config, f, indent=4)
        
    print(f"\nConfiguration saved to {CONFIG_FILE}. You can edit this file directly later.")
    return config

def load_config():
    """Loads configuration from config.json, or runs setup if it doesn't exist."""
    global CONFIG
    if not os.path.exists(CONFIG_FILE):
        CONFIG.update(prompt_for_config()) # CORRECTED: Assign the return value here
    else:
        try:
            with open(CONFIG_FILE, 'r') as f:
                CONFIG.update(json.load(f)) # CORRECTED: Assign the loaded value here
        except (json.JSONDecodeError, TypeError):
            print(f"ERROR: '{CONFIG_FILE}' is corrupted or invalid.")
            print("The configuration process will run again.")
            os.remove(CONFIG_FILE)
            CONFIG.update(prompt_for_config()) # CORRECTED: Assign the return value here

# Load the config on module import
load_config()