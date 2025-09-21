# --- File: utils/bbs_session.py (Final) ---

import asyncio
import logging
import json
from .player import Player
from . import manufacturers_mod
from .web_main_menu_mod import main_menu_loop, ROOM_MAP
import uuid

class BBSSession:
    """
    Manages a single user session, acting as the 'Brain' of the BBS.
    It receives input and sends output through a dedicated adapter.
    """

    def __init__(self, output_adapter, server_state):
        self.output_adapter = output_adapter
        self.server_state = server_state
        self.user_id = str(uuid.uuid4())
        self.session_active = True
        self.player = None

    async def run(self):
        """Main session loop."""
        try:
            await self.handle_login()
            if self.player:
                self.server_state['PLAYERS'][self.user_id] = self.player
                self.player.uid = self.user_id
                logging.info(f"Session started for user: {self.player.username} (ID: {self.player.uid})")
                await main_menu_loop(self.player, self.server_state)
            else:
                await self.output_adapter.send_line("Failed to log in. Disconnecting.")
                self.session_active = False
        
        except asyncio.CancelledError:
            logging.info(f"Session for {self.user_id} was cancelled.")
        except Exception as e:
            logging.error(f"Session error for {self.user_id}: {e}", exc_info=True)
        finally:
            await self.cleanup()

    async def handle_login(self):
        """Manages the login process for the session."""
        from .web_login_mod import LoginManager
        login_manager = LoginManager(self.server_state['config'].get('DB_FILE'), self.server_state['PLAYERS'])
        
        player_data = await login_manager.handle_login_and_registration(self.output_adapter)
        
        if player_data:
            self.player = player_data
            self.player.output_adapter = self.output_adapter
            self.player.bbs_session = self
            await self.set_system_charset(self.player.platform)
            return True
        return False

    async def set_system_charset(self, platform_key):
        """Sets the character set for the web client based on the selected platform."""
        platform_info = manufacturers_mod.PLATFORMS.get(platform_key)
        if platform_info and self.output_adapter.is_websocket:
            charset_path = f"{platform_info['manufacturer']}/{platform_info['charset']}"
            await self.output_adapter.send_charset_command(charset_path)

    async def handle_navigation(self, direction):
        """Handles a 'move' command from the client."""
        current_room = ROOM_MAP.get(self.player.current_room)
        if current_room and direction in current_room['exits']:
            self.player.current_room = current_room['exits'][direction]
        else:
            await self.output_adapter.send_line("You can't go that way.")

    async def cleanup(self):
        """Performs cleanup tasks when the session ends."""
        try:
            if self.player and self.user_id in self.server_state['PLAYERS']:
                del self.server_state['PLAYERS'][self.user_id]
                logging.info(f"Session for user '{self.player.username}' ended.")
            
            await self.output_adapter.close()
        except Exception as e:
            logging.error(f"Error during session cleanup for {self.user_id}: {e}")