# --- File: utils/web_sysop_mod.py ---

import asyncio
import time
import logging
import aiosqlite
import os
import random
import string
import bcrypt

# Constants to replace magic numbers and improve readability
SYSOP_ACCESS_LEVEL = 100
DEFAULT_WAIT_TIME = 1.5

class SysOpManager:
    """Handles the advanced in-game administrative menu for SysOps."""
    def __init__(self, db_file_ref):
        self.db_file = db_file_ref
    
    # --- Main Menu ---
    async def run_menu(self, player, server_context):
        """Main menu loop for the SysOp toolkit."""
        output_adapter = player.output_adapter
        while True:
            await output_adapter.send_line("clear")
            await output_adapter.send_line("--- SYSOP MAIN MENU ---", inverse=True)
            await output_adapter.send_line("1. System Status & Online Users")
            await output_adapter.send_line("2. Broadcast & Kick")
            await output_adapter.send_line("3. User Management (Editor)")
            await output_adapter.send_line("Q. Quit to Main Menu")
            
            choice = await output_adapter.get_input("[SysOp] > ")
            if not choice: continue
            choice = choice.lower()
            
            if choice == '1': await self.show_system_status(player, server_context)
            elif choice == '2': await self.run_broadcast_kick_menu(player, server_context)
            elif choice == '3': await self.run_user_manager(player)
            elif choice == 'q': break
    
    # --- System Status & User Lists ---
    async def show_system_status(self, player, server_context):
        """Displays the server's uptime and lists current online users."""
        output_adapter = player.output_adapter
        await output_adapter.send_line("clear")
        uptime = int(time.time() - server_context['SERVER_START_TIME'])
        h, rem = divmod(uptime, 3600); m, s = divmod(rem, 60)
        await output_adapter.send_line("\n--- System Status ---")
        await output_adapter.send_line(f"Uptime: {h}h {m}m {s}s | Online: {len(server_context['PLAYERS'])} users")
        
        await output_adapter.send_line("\n--- Online Users ---")
        if not server_context['PLAYERS']:
            await output_adapter.send_line("No users are currently online.")
        else:
            for p in server_context['PLAYERS'].values():
                await output_adapter.send_line(f"- {p.username} (Status: {p.status})")
        await output_adapter.get_input("Press Enter to continue...")

    # --- Broadcast & Kick ---
    async def run_broadcast_kick_menu(self, player, server_context):
        output_adapter = player.output_adapter
        await output_adapter.send_line("clear")
        await output_adapter.send_line("--- Broadcast & Kick ---", inverse=True)
        await output_adapter.send_line("(B)roadcast Message to All")
        await output_adapter.send_line("(K)ick User Offline")
        await output_adapter.send_line("(Q)uit to SysOp Menu")
        
        choice = await output_adapter.get_input("[SysOp/BK] > ")
        if not choice: return
        choice = choice.lower()

        if choice == 'b':
            msg = await output_adapter.get_input("Broadcast > ")
            if msg:
                for p in server_context['PLAYERS'].values():
                    await p.output_adapter.send_line(f"\n[!] SYSOP BROADCAST: {msg} [!]")
        elif choice == 'k':
            name_to_kick = await output_adapter.get_input("Kick handle > ")
            if not name_to_kick: return
            
            target = next((p for p in server_context['PLAYERS'].values() if p.username.lower() == name_to_kick.lower()), None)
            
            if not target:
                await output_adapter.send_line("User not found online.")
            elif target.access_level >= player.access_level:
                await output_adapter.send_line("Access denied.")
            else:
                await target.output_adapter.send_line("\nYou have been kicked from the system by a SysOp.")
                target.output_adapter.close()
                await output_adapter.send_line(f"User '{name_to_kick}' kicked.")
            
            await asyncio.sleep(DEFAULT_WAIT_TIME)
        elif choice == 'q':
            pass

    # --- User Management ---
    async def run_user_manager(self, player):
        output_adapter = player.output_adapter
        while True:
            await output_adapter.send_line("clear")
            await output_adapter.send_line("--- User Management ---", inverse=True)
            await output_adapter.send_line("(L)ist All Users")
            await output_adapter.send_line("(E)dit Access Level")
            await output_adapter.send_line("(Q)uit to SysOp Menu")
            
            choice = await output_adapter.get_input("[SysOp/Users] > ")
            if not choice: continue
            choice = choice.lower()
            
            if choice == 'l':
                async with aiosqlite.connect(self.db_file) as db:
                    async with db.execute("SELECT handle, access_level FROM users") as c:
                        users = await c.fetchall()
                await output_adapter.send_line("Handle | Level")
                for u in users:
                    await output_adapter.send_line(f"{u[0]:<15} | {u[1]}")
                await output_adapter.get_input("Press Enter to continue...")
            elif choice == 'e':
                handle = await output_adapter.get_input("Handle to edit: ")
                if not handle: continue
                new_level_str = await output_adapter.get_input("New access level: ")
                try:
                    new_level = int(new_level_str)
                    async with aiosqlite.connect(self.db_file) as db:
                        await db.execute("UPDATE users SET access_level=? WHERE handle=?", (new_level, handle))
                        await db.commit()
                    await output_adapter.send_line("User access level updated.")
                except ValueError:
                    await output_adapter.send_line("Invalid level.")
                await asyncio.sleep(DEFAULT_WAIT_TIME)
            elif choice == 'q':
                break