# C:\Getro_Me_Some_Retro_Arcade\utils\connection_manager.py

import logging
import time
from collections import defaultdict
from . import config_loader # <-- Relative import

# --- Module-level Globals ---
BANNED_IPS = set()
CONNECTION_HISTORY = defaultdict(list)

def load_banned_ips():
    """Loads the list of banned IPs from the ban file."""
    try:
        ban_file_path = config_loader.CONFIG['BAN_FILE']
        with open(ban_file_path, 'r') as f:
            for line in f:
                BANNED_IPS.add(line.strip())
        logging.info(f"Loaded {len(BANNED_IPS)} banned IP addresses.")
    except FileNotFoundError:
        logging.warning(f"Ban file not found at '{ban_file_path}'. Creating a new one.")
        open(config_loader.CONFIG['BAN_FILE'], 'w').close()
    except KeyError:
        logging.error("BAN_FILE not defined in configuration. IP banning is disabled.")

def check_and_ban_ip(ip_address):
    """
    Checks an IP for excessive connections and bans it if the limit is exceeded.
    Returns a tuple (is_ok, reason).
    """
    if ip_address in BANNED_IPS:
        return False, "IP is permanently banned."

    throttle_window = int(config_loader.CONFIG.get('THROTTLE_WINDOW_SECONDS', 60))
    limit_ago = time.time() - throttle_window
    CONNECTION_HISTORY[ip_address] = [t for t in CONNECTION_HISTORY[ip_address] if t > limit_ago]

    CONNECTION_HISTORY[ip_address].append(time.time())

    connection_limit = int(config_loader.CONFIG.get('THROTTLE_CONNECTION_LIMIT', 12))
    if len(CONNECTION_HISTORY[ip_address]) > connection_limit:
        logging.warning(f"IP {ip_address} exceeded connection limit. Banning permanently.")
        try:
            with open(config_loader.CONFIG['BAN_FILE'], 'a') as f:
                f.write(f"{ip_address}\n")
            BANNED_IPS.add(ip_address)
            return False, "Exceeded connection limit. You have been permanently banned."
        except KeyError:
             logging.error("BAN_FILE not defined in configuration. Cannot save new ban.")
             return False, "Exceeded connection limit."

    return True, None