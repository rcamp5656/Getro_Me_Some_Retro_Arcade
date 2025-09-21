# C:\Getro_Me_Some_Retro_Arcade\utils\player.py

import uuid
import time

class Player:
    """Represents the state of a single connected user."""
    def __init__(self, reader, writer):
        self.uid = str(uuid.uuid4())
        self.reader = reader
        self.writer = writer
        self.username = None
        self.platform = None
        self.manufacturer = None
        self.char_to_code = {}
        self.code_to_char = {}
        self.session_speed = 0.01
        self.current_room = 'hub'
        self.status = 'idle'
        self.access_level = 0
        self.connected_since = time.time()
        self.last_activity = time.time()
        self.is_connected = True