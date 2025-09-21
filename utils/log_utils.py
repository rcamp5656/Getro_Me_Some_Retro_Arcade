# C:\Atari_BBS\utils\log_utils.py

import datetime

def log_session_info(message):
    timestamp = datetime.datetime.now().strftime("[%Y-%m-%d %H:%M:%S]")
    print(f"{timestamp} [SESSION] {message}")

def log_message(message):
    timestamp = datetime.datetime.now().strftime("[%Y-%m-%d %H:%M:%S]")
    print(f"{timestamp} [MESSAGE] {message}")