# --- File: utils/web_login_mod.py ---

import asyncio
import bcrypt
import random
import string
import aiosqlite
import logging

from . import log_utils
from .player import Player
from . import manufacturers_mod

class LoginManager:
    """Manages the login and registration process for new users."""
    def __init__(self, db_file, players_ref):
        self.db_file = db_file
        self.players = players_ref

    async def handle_login_and_registration(self, output_adapter):
        """
        Manages login, registration, and platform selection using an output adapter.
        Returns a fully configured Player object on success.
        """
        await output_adapter.send_line("\r\n--- Welcome to the Getro Me Some Retro Arcade ---")
        
        # --- Platform Selection ---
        await output_adapter.send_line("\r\n-- CHOOSE YOUR SYSTEM --")
        platforms = list(manufacturers_mod.PLATFORMS.keys())
        for i, key in enumerate(platforms, 1):
            await output_adapter.send_line(f" ({i}) {manufacturers_mod.PLATFORMS[key]['name']}")
        
        platform_choice = await output_adapter.get_input("\r\nSelect a system: ")
        
        try:
            choice_index = int(platform_choice) - 1
            if 0 <= choice_index < len(platforms):
                selected_platform_key = platforms[choice_index]
            else:
                await output_adapter.send_line("Invalid selection. Defaulting to C64.")
                selected_platform_key = 'C64'
        except (ValueError, IndexError):
            await output_adapter.send_line("Invalid input. Defaulting to C64.")
            selected_platform_key = 'C64'
        
        await output_adapter.send_line(f"Platform set to: {manufacturers_mod.PLATFORMS[selected_platform_key]['name']}\r\n")

        # --- Login/Registration Loop ---
        while True:
            await output_adapter.send_line("Login or Register? [L/R]")
            user_input = await output_adapter.get_input("> ")
            user_input = user_input.strip().upper()

            if user_input == 'L':
                player_data = await self._handle_login(output_adapter)
                if player_data:
                    return Player(None, None, player_data['handle'], player_data['access_level'], player_data['cypher_level'], selected_platform_key)
            elif user_input == 'R':
                await self._handle_registration(output_adapter)
            else:
                await output_adapter.send_line("Invalid choice. Please enter 'L' or 'R'.")

    # (The following methods are simplified placeholders and assume an aiosqlite DB)
    
    async def _handle_login(self, output_adapter):
        """Handles the login process."""
        handle = await output_adapter.get_input("Handle: ")
        password = await output_adapter.get_input("Password: ", echo=False)
        
        async with aiosqlite.connect(self.db_file) as db:
            async with db.execute("SELECT password, access_level, cypher_level FROM users WHERE handle = ?", (handle,)) as cursor:
                user_data = await cursor.fetchone()

        if user_data:
            hashed_pw = user_data[0]
            # Verify the password with bcrypt
            if bcrypt.checkpw(password.encode('utf-8'), hashed_pw):
                await output_adapter.send_line("\r\nLogin successful.")
                return {'handle': handle, 'access_level': user_data[1], 'cypher_level': user_data[2]}
        
        await output_adapter.send_line("\r\nInvalid handle or password.")
        return None

    async def _handle_registration(self, output_adapter):
        """Handles the user registration process."""
        handle = await output_adapter.get_input("New Handle: ")
        # Check if handle is already taken
        async with aiosqlite.connect(self.db_file) as db:
            async with db.execute("SELECT handle FROM users WHERE handle = ?", (handle,)) as cursor:
                if await cursor.fetchone():
                    await output_adapter.send_line("That handle is already taken.")
                    return

        password = await output_adapter.get_input("New Password: ", echo=False)
        hashed_pw = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt())
        
        async with aiosqlite.connect(self.db_file) as db:
            await db.execute("INSERT INTO users (handle, password) VALUES (?, ?)", (handle, hashed_pw))
            await db.commit()
        
        await output_adapter.send_line("Registration successful. You can now log in.")