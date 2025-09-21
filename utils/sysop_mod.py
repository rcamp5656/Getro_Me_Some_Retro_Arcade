# --- File: utils/sysop_mod.py (FINAL) ---
import time
import aiosqlite
import random
import string
import bcrypt
import os
import textwrap
import re

from . import general_translator_mod as utils
from . import log_utils

# Constants to replace magic numbers and improve readability
SYSOP_ACCESS_LEVEL = 100
DEFAULT_WAIT_TIME = 1.5
MESSAGE_LIMIT_DEFAULT = 500  # Default max messages for a new forum
MESSAGES_PER_PAGE = 10 # For paginated lists
FILE_BROWSER_PAGE_SIZE = 15 # Number of files to display per page

DB_FILE = "bbs.sqlite"
FILE_DIR = "BBS_FILES"
BAN_FILE = "banned_ips.txt"

# Comprehensive list of common Atari 8-bit file extensions
ATARI_EXTENSIONS = {
    '.bas', '.bin', '.exe', '.com', '.obj', '.xex', '.obx', '.atr', '.dcm',
    '.cas', '.txt', '.doc', '.asc', '.lst', '.mac', '.asm', '.m65', '.art',
    '.fnt', '.chr', '.pic', '.scr', '.mid', '.smp', '.wav', '.mus', '.voc',
    '.snd', '.rle', '.img', '.dsk', '.jdl', '.jex', '.gsh', '.cfg', '.dat',
    '.sys', '.ovl', '.ovr', '.drv', '.hnd', '.lib', '.prc', '.prg'
}

class SysOpManager:
    """Handles the advanced in-game administrative menu for SysOps."""
    def __init__(self, players_ref, start_time_ref, server_funcs_ref, db_file_ref):
        self.players = players_ref
        self.start_time = start_time_ref
        self.server_functions = server_funcs_ref
        self.db_file = db_file_ref
    
    # --- Main Menu ---
    async def run_menu(self, player):
        """Main menu loop for the SysOp toolkit."""
        w, r = player.writer, player.reader
        while True:
            await utils.bbs_print(r, w, utils.CLEAR_SCREEN, player.session_speed)
            await utils.bbs_print(r, w, "--- SYSOP MAIN MENU ---", player.session_speed, inverse=True)
            await utils.bbs_print(r, w, "1. System Status & Online Users", player.session_speed)
            await utils.bbs_print(r, w, "2. Broadcast & Kick", player.session_speed)
            await utils.bbs_print(r, w, "3. User Management (Editor)", player.session_speed)
            await utils.bbs_print(r, w, "4. Message Base Management (Editor)", player.session_speed)
            await utils.bbs_print(r, w, "5. File Base Management (Editor)", player.session_speed)
            await utils.bbs_print(r, w, "6. ATASCII Text Editor", player.session_speed)
            await utils.bbs_print(r, w, "Q. Quit to Main Menu", player.session_speed)
            choice = (await utils.prompt_for_input(r, w, "[SysOp] > ", player.session_speed)).lower()
            
            if choice == '1': await self.show_system_status(player)
            elif choice == '2': await self.run_broadcast_kick_menu(player)
            elif choice == '3': await self.run_user_manager(player)
            elif choice == '4': await self._run_message_manager(player)
            elif choice == '5': await self.run_file_manager(player)
            elif choice == '6': await self.run_text_editor(player)
            elif choice == 'q': break
    
    # --- System Status & User Lists ---
    async def show_system_status(self, player):
        """Displays the server's uptime and lists current online users."""
        await utils.bbs_print(player.reader, player.writer, utils.CLEAR_SCREEN, player.session_speed)
        uptime = int(time.time() - self.start_time)
        h, rem = divmod(uptime, 3600); m, s = divmod(rem, 60)
        await utils.bbs_print(player.reader, player.writer, "\n--- System Status ---", player.session_speed)
        await utils.bbs_print(player.reader, player.writer, f"Uptime: {h}h {m}m {s}s | Online: {len(self.players)} users", player.session_speed)
        
        await utils.bbs_print(player.reader, player.writer, "\n--- Online Users ---", player.session_speed)
        if not self.players:
            await utils.bbs_print(player.reader, player.writer, "No users are currently online.", player.session_speed)
        else:
            for p in self.players.values():
                await utils.bbs_print(player.reader, player.writer, f"- {p.name} (IP: {p.addr[0]}, Lvl: {p.access_level}, Status: {p.status})", player.session_speed)
        await utils.prompt_for_enter(player.reader, player.writer, player.session_speed)

    # --- Broadcast & Kick ---
    async def run_broadcast_kick_menu(self, player):
        w, r = player.writer, player.reader
        while True:
            await utils.bbs_print(r, w, utils.CLEAR_SCREEN, player.session_speed)
            await utils.bbs_print(r, w, "--- Broadcast & Kick ---", player.session_speed, inverse=True)
            await utils.bbs_print(r, w, "(B)roadcast Message to All", player.session_speed)
            await utils.bbs_print(r, w, "(K)ick User Offline", player.session_speed)
            await utils.bbs_print(r, w, "(A)dd IP to Ban List", player.session_speed)
            await utils.bbs_print(r, w, "(Q)uit to SysOp Menu", player.session_speed)
            choice = (await utils.prompt_for_input(r, w, "[SysOp/BK] > ", player.session_speed)).lower()
            if choice == 'b':
                msg = await utils.prompt_for_input(r, w, "Broadcast > ", player.session_speed)
                if msg: await self.server_functions['broadcast'](f"\n[!] SYSOP BROADCAST: {msg} [!]", exclude_uid=player.uid)
            elif choice == 'k':
                name_to_kick = await utils.prompt_for_input(r, w, "Kick handle > ", player.session_speed)
                target = await self.server_functions['find_player'](name_to_kick)
                if not target: await utils.bbs_print(r, w, "User not found online.", player.session_speed)
                elif target == player: await utils.bbs_print(r, w, "You can't kick yourself.", player.session_speed)
                elif target.access_level >= player.access_level: await utils.bbs_print(r, w, "Access denied.", player.session_speed)
                else:
                    # FIX: Corrected bbs_print call to include the reader object
                    await utils.bbs_print(target.reader, target.writer, "\nYou have been kicked from the system by a SysOp.", target.session_speed)
                    await self.server_functions['disconnect'](target)
                    await utils.bbs_print(r, w, f"User '{name_to_kick}' kicked.", player.session_speed)
                await utils.wait(DEFAULT_WAIT_TIME)
            elif choice == 'a':
                ip_to_ban = await utils.prompt_for_input(r, w, "IP to ban > ", player.session_speed)
                with open(BAN_FILE, "a") as f: f.write(f"{ip_to_ban}\n")
                await utils.bbs_print(r, w, f"IP '{ip_to_ban}' added to ban list.", player.session_speed)
                await utils.wait(DEFAULT_WAIT_TIME)
            elif choice == 'q': break

    # --- User Management ---
    async def run_user_manager(self, player):
        w, r = player.writer, player.reader
        while True:
            await utils.bbs_print(r, w, utils.CLEAR_SCREEN, player.session_speed)
            await utils.bbs_print(r, w, "--- User Management ---", player.session_speed, inverse=True)
            await utils.bbs_print(r, w, "(L)ist All Users", player.session_speed)
            await utils.bbs_print(r, w, "(E)dit Access Level", player.session_speed)
            await utils.bbs_print(r, w, "(R)eset Password", player.session_speed)
            await utils.bbs_print(r, w, "(D)elete User", player.session_speed)
            await utils.bbs_print(r, w, "(Q)uit to SysOp Menu", player.session_speed)
            choice = (await utils.prompt_for_input(r, w, "[SysOp/Users] > ", player.session_speed)).lower()
            if choice == 'l':
                async with aiosqlite.connect(self.db_file) as db:
                    async with db.execute("SELECT id, handle, access_level, cypher_level FROM users ORDER BY id") as c: users = await c.fetchall()
                await utils.bbs_print(r, w, "ID | Handle          | Level | Cypher", player.session_speed)
                for u in users: await utils.bbs_print(r, w, f"{u[0]:<2} | {u[1]:<15} | {u[2]:<5} | {u[3]}", player.session_speed)
                await utils.prompt_for_enter(r, w, player.session_speed)
            elif choice == 'e':
                handle = await utils.prompt_for_input(r, w, "Handle to edit: ", player.session_speed)
                if not handle: continue
                new_level_str = await utils.prompt_for_input(r, w, "New access level: ", player.session_speed)
                new_cypher_str = await utils.prompt_for_input(r, w, "New cypher level: ", player.session_speed)
                try:
                    async with aiosqlite.connect(self.db_file) as db:
                        updates = []
                        params = []
                        if new_level_str.isdigit():
                            updates.append("access_level=?")
                            params.append(int(new_level_str))
                        if new_cypher_str.isdigit():
                            updates.append("cypher_level=?")
                            params.append(int(new_cypher_str))
                        if updates:
                            query = "UPDATE users SET " + ", ".join(updates) + " WHERE handle=?"
                            params.append(handle)
                            await db.execute(query, params)
                            await db.commit()
                            await utils.bbs_print(r, w, "User stats updated.", player.session_speed)
                        else:
                            await utils.bbs_print(r, w, "No changes made.", player.session_speed)
                except ValueError: await utils.bbs_print(r, w, "Invalid level.", player.session_speed)
                await utils.wait(DEFAULT_WAIT_TIME)
            elif choice == 'r':
                handle = await utils.prompt_for_input(r, w, "Handle to reset password for: ", player.session_speed)
                temp_pass = ''.join(random.choices(string.ascii_letters + string.digits, k=8))
                hashed_pw = bcrypt.hashpw(temp_pass.encode('utf-8'), bcrypt.gensalt())
                async with aiosqlite.connect(self.db_file) as db:
                    await db.execute("UPDATE users SET password=?, temp_password=1 WHERE handle=?", (hashed_pw, handle)); await db.commit()
                
                await utils.bbs_print(r, w, f"\nPassword for '{handle}' has been reset.", player.session_speed)
                await utils.bbs_print(r, w, "The new temporary password is:", player.session_speed)
                await utils.bbs_print(r, w, f"{temp_pass}", player.session_speed)
                
                await utils.prompt_for_enter(r, w, player.session_speed)
            elif choice == 'd':
                handle = await utils.prompt_for_input(r, w, "Handle to DELETE: ", player.session_speed)
                confirm = await utils.prompt_for_input(r, w, f"Type '{handle}' again to confirm deletion: ", player.session_speed)
                if handle and handle == confirm:
                    async with aiosqlite.connect(self.db_file) as db:
                        await db.execute("DELETE FROM users WHERE handle=?", (handle,)); await db.commit()
                    await utils.bbs_print(r, w, "User deleted.", player.session_speed)
                else: await utils.bbs_print(r, w, "Confirmation failed.", player.session_speed)
                await utils.wait(DEFAULT_WAIT_TIME)
            elif choice == 'q': break
            
    # --- Message Management ---
    async def _run_message_manager(self, player):
        """Main loop for SysOp message base management."""
        w, r = player.writer, player.reader
        while True:
            await utils.bbs_print(r, w, utils.CLEAR_SCREEN, player.session_speed)
            await utils.bbs_print(r, w, "--- Message Base Management ---", player.session_speed, inverse=True)
            await utils.bbs_print(r, w, "1. Manage Forums (Create, Edit, Delete)", player.session_speed)
            await utils.bbs_print(r, w, "2. Manage Forum Content (Read, Delete)", player.session_speed)
            await utils.bbs_print(r, w, "Q. Quit to SysOp Menu", player.session_speed)
            choice = (await utils.prompt_for_input(r, w, "[SysOp/Msgs] > ", player.session_speed)).lower()

            if choice == '1': await self._run_forum_manager(player)
            elif choice == '2': await self._run_content_manager(player)
            elif choice == 'q': break

    async def _run_forum_manager(self, player):
        """Allows SysOp to create, edit, and delete message bases."""
        w, r = player.writer, player.reader
        await self._ensure_forums_table()
        while True:
            await utils.bbs_print(r, w, utils.CLEAR_SCREEN, player.session_speed)
            await utils.bbs_print(r, w, "--- Forum Manager ---", player.session_speed, inverse=True)
            await utils.bbs_print(r, w, "(L)ist All Forums", player.session_speed)
            await utils.bbs_print(r, w, "(C)reate New Forum", player.session_speed)
            await utils.bbs_print(r, w, "(E)dit Forum Settings", player.session_speed)
            await utils.bbs_print(r, w, "(D)elete Forum", player.session_speed)
            await utils.bbs_print(r, w, "(Q)uit to Message Manager", player.session_speed)
            choice = (await utils.prompt_for_input(r, w, "[SysOp/Forums] > ", player.session_speed)).lower()

            if choice == 'l': await self._list_forums(player)
            elif choice == 'c': await self._create_forum(player)
            elif choice == 'e': await self._edit_forum(player)
            elif choice == 'd': await self._delete_forum(player)
            elif choice == 'q': break

    async def _ensure_forums_table(self):
        """Creates the 'forums' table if it doesn't exist."""
        async with aiosqlite.connect(self.db_file) as db:
            await db.execute('CREATE TABLE IF NOT EXISTS forums (id INTEGER PRIMARY KEY, name TEXT UNIQUE, group_type TEXT, max_messages INTEGER)')
            await db.commit()

    async def _list_forums(self, player):
        """Lists all forums with their settings."""
        w, r = player.writer, player.reader
        await utils.bbs_print(r, w, utils.CLEAR_SCREEN, player.session_speed)
        await utils.bbs_print(r, w, "--- Forums List ---", player.session_speed, inverse=True)
        async with aiosqlite.connect(self.db_file) as db:
            async with db.execute("SELECT id, name, group_type, max_messages FROM forums ORDER BY id") as c: forums = await c.fetchall()
        for f in forums:
            await utils.bbs_print(r, w, f"ID {f[0]}: Name: {f[1]} | Group: {f[2]} | Max Msgs: {f[3]}", player.session_speed)
        await utils.prompt_for_enter(r, w, player.session_speed)

    async def _create_forum(self, player):
        """Guides SysOp to create a new forum."""
        w, r = player.writer, player.reader
        name = await utils.prompt_for_input(r, w, "New forum name: ", player.session_speed)
        group = await utils.prompt_for_input(r, w, "Group Type (e.g., General, Dev, Support): ", player.session_speed)
        try:
            async with aiosqlite.connect(self.db_file) as db:
                await db.execute("INSERT INTO forums (name, group_type, max_messages) VALUES (?, ?, ?)", (name, group, MESSAGE_LIMIT_DEFAULT))
                await db.commit()
            await utils.bbs_print(r, w, f"Forum '{name}' created with ID.", player.session_speed)
        except aiosqlite.IntegrityError:
            await utils.bbs_print(r, w, "Error: A forum with that name already exists.", player.session_speed)
        await utils.wait(DEFAULT_WAIT_TIME)

    async def _edit_forum(self, player):
        """Allows SysOp to edit an existing forum's settings."""
        w, r = player.writer, player.reader
        await self._list_forums(player)
        forum_id = await utils.prompt_for_input(r, w, "Forum ID to edit: ", player.session_speed)
        if not forum_id.isdigit(): await utils.bbs_print(r, w, "Invalid ID.", player.session_speed); await utils.wait(DEFAULT_WAIT_TIME); return
        
        name = await utils.prompt_for_input(r, w, "New name (leave blank to skip): ", player.session_speed)
        group = await utils.prompt_for_input(r, w, "New group (leave blank to skip): ", player.session_speed)
        max_msgs_str = await utils.prompt_for_input(r, w, "New max messages (leave blank to skip): ", player.session_speed)
        
        try:
            async with aiosqlite.connect(self.db_file) as db:
                # Update logic is a bit more complex now
                updates = []
                params = []
                if name:
                    updates.append("name=?")
                    params.append(name)
                if group:
                    updates.append("group_type=?")
                    params.append(group)
                if max_msgs_str.isdigit():
                    updates.append("max_messages=?")
                    params.append(int(max_msgs_str))
                
                if updates:
                    query = "UPDATE forums SET " + ", ".join(updates) + " WHERE id=?"
                    params.append(forum_id)
                    await db.execute(query, params)
                    await db.commit()
                    await utils.bbs_print(r, w, "Forum updated.", player.session_speed)
                else:
                    await utils.bbs_print(r, w, "No changes made.", player.session_speed)
        except Exception as e:
            await utils.bbs_print(r, w, f"Error updating forum: {e}", player.session_speed)
        await utils.wait(DEFAULT_WAIT_TIME)

    async def _delete_forum(self, player):
        """Deletes a forum and all of its messages."""
        w, r = player.writer, player.reader
        await self._list_forums(player)
        forum_id = await utils.prompt_for_input(r, w, "Forum ID to DELETE: ", player.session_speed)
        confirm = await utils.prompt_for_input(r, w, "Type 'delete' to confirm: ", player.session_speed)
        if confirm.lower() == 'delete' and forum_id.isdigit():
            async with aiosqlite.connect(self.db_file) as db:
                await db.execute("DELETE FROM forums WHERE id=?", (forum_id,))
                await db.execute("DELETE FROM messages WHERE recipient=?", (f"forum-{forum_id}",))
                await db.commit()
            await utils.bbs_print(r, w, f"Forum ID {forum_id} and all its messages deleted.", player.session_speed)
        else:
            await utils.bbs_print(r, w, "Deletion cancelled.", player.session_speed)
        await utils.wait(DEFAULT_WAIT_TIME)

    async def _run_content_manager(self, player):
        """SysOp tool to manage content in a specific forum."""
        w, r = player.writer, player.reader
        await self._list_forums(player)
        forum_id_str = await utils.prompt_for_input(r, w, "Enter forum ID to manage: ", player.session_speed)
        if not forum_id_str.isdigit():
            await utils.bbs_print(r, w, "Invalid ID.", player.session_speed); await utils.wait(DEFAULT_WAIT_TIME); return
        
        while True:
            await utils.bbs_print(r, w, utils.CLEAR_SCREEN, player.session_speed)
            await utils.bbs_print(r, w, f"--- Managing Forum #{forum_id_str} ---", player.session_speed, inverse=True)
            await utils.bbs_print(r, w, "(L)ist Recent Messages", player.session_speed)
            await utils.bbs_print(r, w, "(D)elete Message by ID", player.session_speed)
            await utils.bbs_print(r, w, "(Q)uit to Message Manager", player.session_speed)
            choice = (await utils.prompt_for_input(r, w, "[SysOp/Content] > ", player.session_speed)).lower()

            if choice == 'l':
                await self._list_messages_in_forum(player, forum_id_str)
            elif choice == 'd':
                msg_id = await utils.prompt_for_input(r, w, "Message ID to DELETE: ", player.session_speed)
                confirm = await utils.prompt_for_input(r, w, "Type 'delete' to confirm: ", player.session_speed)
                if confirm.lower() == 'delete':
                    async with aiosqlite.connect(self.db_file) as db:
                        await db.execute("DELETE FROM messages WHERE id=? AND recipient=?", (msg_id, f"forum-{forum_id_str}"))
                        await db.commit()
                    await utils.bbs_print(r, w, "Message deleted.", player.session_speed)
                else: await utils.bbs_print(r, w, "Deletion cancelled.", player.session_speed)
                await utils.wait(DEFAULT_WAIT_TIME)
            elif choice == 'q': break

    async def _list_messages_in_forum(self, player, forum_id_str):
        """Lists recent messages in a specified forum."""
        w, r = player.writer, player.reader
        async with aiosqlite.connect(self.db_file) as db:
            async with db.execute("SELECT id, sender, recipient, subject FROM messages WHERE recipient=? ORDER BY timestamp DESC LIMIT ?", (f"forum-{forum_id_str}", MESSAGES_PER_PAGE)) as c: msgs = await c.fetchall()
        for msg in msgs: await utils.bbs_print(r, w, f"ID {msg[0]}: {msg[1]} -> {msg[2]} | {msg[3]}", player.session_speed)
        await utils.prompt_for_enter(r, w, player.session_speed)
    
    # --- File Management ---
    async def run_file_manager(self, player):
        """Main menu loop for the file management system."""
        w, r = player.writer, player.reader
        await self._ensure_files_table() # Ensure the table exists
        while True:
            await utils.bbs_print(r, w, utils.CLEAR_SCREEN, player.session_speed)
            await utils.bbs_print(r, w, "--- File Management ---", player.session_speed, inverse=True)
            await utils.bbs_print(r, w, "1. File Browser & Search", player.session_speed)
            await utils.bbs_print(r, w, "2. Import Directory", player.session_speed)
            await utils.bbs_print(r, w, "3. Maintenance (Rename, Delete)", player.session_speed)
            await utils.bbs_print(r, w, "Q. Quit to SysOp Menu", player.session_speed)
            choice = (await utils.prompt_for_input(r, w, "[SysOp/Files] > ", player.session_speed)).lower()

            if choice == '1': await self._run_file_browser(player)
            elif choice == '2': await self._run_import_utility(player)
            elif choice == '3': await self._run_maintenance_menu(player)
            elif choice == 'q': break

    async def _ensure_files_table(self):
        """Creates the 'files' table if it doesn't exist."""
        async with aiosqlite.connect(self.db_file) as db:
            await db.execute('''
                CREATE TABLE IF NOT EXISTS files (
                    id TEXT PRIMARY KEY, filename TEXT UNIQUE, uploader_handle TEXT,
                    description TEXT, parent_dir TEXT
                )''')
            await db.commit()
    
    async def _get_next_hex_id(self):
        """Generates the next unique hexadecimal ID for a new file."""
        async with aiosqlite.connect(self.db_file) as db:
            async with db.execute("SELECT id FROM files ORDER BY id DESC LIMIT 1") as c:
                last_id = await c.fetchone()
        
        if last_id:
            try:
                last_int = int(last_id[0], 16)
                next_int = last_int + 1
                return f'{next_int:X}'
            except (ValueError, TypeError):
                return '1' # Fallback to 1 if the last ID is invalid
        return '1'

    async def _run_file_browser(self, player):
        """Allows SysOp to list and search files in the database."""
        w, r = player.writer, player.reader
        while True:
            await utils.bbs_print(r, w, utils.CLEAR_SCREEN, player.session_speed)
            await utils.bbs_print(r, w, "--- File Browser & Search ---", player.session_speed, inverse=True)
            await utils.bbs_print(r, w, "(L)ist All Files", player.session_speed)
            await utils.bbs_print(r, w, "(S)earch for a File", player.session_speed)
            await utils.bbs_print(r, w, "(Q)uit to File Manager", player.session_speed)
            choice = (await utils.prompt_for_input(r, w, "[SysOp/Browser] > ", player.session_speed)).lower()

            if choice == 'l':
                await self._list_all_files(player)
            elif choice == 's':
                term = await utils.prompt_for_input(r, w, "Search term: ", player.session_speed)
                await self._search_files(player, term)
            elif choice == 'q':
                break

    async def _list_all_files(self, player):
        """Lists all files in a paginated format."""
        w, r = player.writer, player.reader
        page = 0
        while True:
            await utils.bbs_print(r, w, utils.CLEAR_SCREEN, player.session_speed)
            await utils.bbs_print(r, w, "--- All Files ---", player.session_speed, inverse=True)
            
            offset = page * FILE_BROWSER_PAGE_SIZE
            async with aiosqlite.connect(self.db_file) as db:
                async with db.execute("SELECT id, filename, parent_dir FROM files ORDER BY id LIMIT ? OFFSET ?", (FILE_BROWSER_PAGE_SIZE + 1, offset)) as c: files = await c.fetchall()
            
            has_more = len(files) > FILE_BROWSER_PAGE_SIZE
            if has_more: files.pop()
            
            if not files and page == 0:
                await utils.bbs_print(r, w, "No files found.", player.session_speed)
                await utils.wait(DEFAULT_WAIT_TIME)
                break
            elif not files and page > 0:
                page -= 1
                continue
                
            for f in files: await utils.bbs_print(r, w, f"ID {f[0]}: {f[1]} | Parent: {f[2]}", player.session_speed)

            page_info = f"Page {page + 1}"
            if page > 0: page_info += " (P)rev"
            if has_more: page_info += " (N)ext"
            await utils.bbs_print(r, w, page_info, player.session_speed)
            
            choice = await utils.prompt_for_input(r, w, "\r(Q)uit or navigate: ", player.session_speed)
            choice = choice.lower() if choice else ''

            if choice == 'q': break
            elif choice == 'n' and has_more: page += 1
            elif choice == 'p' and page > 0: page -= 1

    async def _search_files(self, player, term):
        """Searches the file database by filename, uploader, or description."""
        w, r = player.writer, player.reader
        async with aiosqlite.connect(self.db_file) as db:
            query = "SELECT id, filename, uploader_handle, parent_dir FROM files WHERE filename LIKE ? OR uploader_handle LIKE ? OR description LIKE ? OR parent_dir LIKE ?"
            params = (f"%{term}%", f"%{term}%", f"%{term}%", f"%{term}%")
            async with db.execute(query, params) as c: results = await c.fetchall()
        
        if not results:
            await utils.bbs_print(r, w, "No files found matching that term.", player.session_speed)
        else:
            await utils.bbs_print(r, w, f"Found {len(results)} results:", player.session_speed)
            for f in results: await utils.bbs_print(r, w, f"ID {f[0]}: {f[1]} | Uploader: {f[2]} | Parent: {f[3]}", player.session_speed)
        await utils.prompt_for_enter(r, w, player.session_speed)

    def _shorten_filename(self, long_name, existing_filenames):
        """Converts a long filename to an 8.3 format, handling conflicts."""
        base, ext = os.path.splitext(long_name)
        ext = ext.lstrip('.').upper()
        if len(ext) > 3: ext = '---' # Truncate long extensions
        
        sanitized_base = re.sub(r'[^a-zA-Z0-9]', '', base).upper()
        short_base = sanitized_base[:8]
        
        count = 0
        while True:
            candidate = f"{short_base[:8].upper()}"
            if count > 0:
                # Add a tilde and number if there's a conflict
                candidate = f"{short_base[:7].upper()}~{count}"
            
            final_name = f"{candidate.upper()[:8]}.{ext}"
            if final_name not in existing_filenames:
                return final_name
            
            count += 1
            if count > 999: # Safety break to prevent infinite loops
                break
        return "ERROR.---" # Return a generic error name

    async def _run_import_utility(self, player):
        """Recursively imports a directory of files into the database."""
        w, r = player.writer, player.reader
        await utils.bbs_print(r, w, utils.CLEAR_SCREEN, player.session_speed)
        await utils.bbs_print(r, w, "--- Directory Importer ---", player.session_speed, inverse=True)
        path = await utils.prompt_for_input(r, w, "Enter directory path to import: ", player.session_speed)
        
        if not os.path.isdir(path):
            await utils.bbs_print(r, w, "Error: Directory not found.", player.session_speed)
            await utils.wait(DEFAULT_WAIT_TIME)
            return

        parent_dir_name = os.path.basename(os.path.abspath(path))
        
        imported_count = await self._scan_directory(path, parent_dir_name)
        
        await utils.bbs_print(r, w, f"Import complete. Added {imported_count} files.", player.session_speed)
        await utils.prompt_for_enter(r, w, player.session_speed)

    async def _scan_directory(self, path, parent_dir):
        """Recursive function to traverse and import files."""
        count = 0
        async with aiosqlite.connect(self.db_file) as db:
            async with db.execute("SELECT filename FROM files") as c:
                existing_filenames = {row[0] for row in await c.fetchall()}

        for entry in os.scandir(path):
            if entry.is_file():
                if os.path.splitext(entry.name)[1].lower() in ATARI_EXTENSIONS:
                    short_name = self._shorten_filename(entry.name, existing_filenames)
                    next_id = await self._get_next_hex_id()
                    description = f"Imported file from {parent_dir}"
                    async with aiosqlite.connect(self.db_file) as db:
                        await db.execute("INSERT OR IGNORE INTO files (id, filename, uploader_handle, description, parent_dir) VALUES (?, ?, ?, ?, ?)",
                                        (next_id, short_name, 'SysOp', description, parent_dir))
                        await db.commit()
                        count += 1
            elif entry.is_dir():
                count += await self._scan_directory(entry.path, entry.name)
        return count

    async def _run_maintenance_menu(self, player):
        """Allows SysOp to rename and delete files from the database."""
        w, r = player.writer, player.reader
        while True:
            await utils.bbs_print(r, w, utils.CLEAR_SCREEN, player.session_speed)
            await utils.bbs_print(r, w, "--- File Maintenance ---", player.session_speed, inverse=True)
            await utils.bbs_print(r, w, "(R)ename File", player.session_speed)
            await utils.bbs_print(r, w, "(D)elete File", player.session_speed)
            await utils.bbs_print(r, w, "(Q)uit to File Manager", player.session_speed)
            choice = (await utils.prompt_for_input(r, w, "[SysOp/Maint] > ", player.session_speed)).lower()

            if choice == 'r': await self._rename_file(player)
            elif choice == 'd': await self._delete_file(player)
            elif choice == 'q': break
    
    async def _rename_file(self, player):
        w, r = player.writer, player.reader
        file_id = await utils.prompt_for_input(r, w, "File ID to rename: ", player.session_speed)
        new_name = await utils.prompt_for_input(r, w, "New filename: ", player.session_speed)
        async with aiosqlite.connect(self.db_file) as db:
            async with db.execute("SELECT filename FROM files WHERE id=?", (file_id,)) as c: res = await c.fetchone()
        if res:
            old_path = os.path.join(FILE_DIR, res[0]); new_path = os.path.join(FILE_DIR, new_name)
            try:
                os.rename(old_path, new_path)
                async with aiosqlite.connect(self.db_file) as db:
                    await db.execute("UPDATE files SET filename=? WHERE id=?", (new_name, file_id)); await db.commit()
                await utils.bbs_print(r, w, "File renamed successfully.", player.session_speed)
            except OSError as e: await utils.bbs_print(r, w, f"OS Error: {e}", player.session_speed)
        else: await utils.bbs_print(r, w, "File ID not found.", player.session_speed)
        await utils.wait(DEFAULT_WAIT_TIME)
    
    async def _delete_file(self, player):
        w, r = player.writer, player.reader
        file_id = await utils.prompt_for_input(r, w, "File ID to DELETE: ", player.session_speed)
        confirm = await utils.prompt_for_input(r, w, "Type 'delete' to confirm: ", player.session_speed)
        if confirm.lower() == 'delete':
            async with aiosqlite.connect(self.db_file) as db:
                async with db.execute("SELECT filename FROM files WHERE id=?", (file_id,)) as c: res = await c.fetchone()
            if res:
                try: os.remove(os.path.join(FILE_DIR, res[0]))
                except FileNotFoundError: await utils.bbs_print(r, w, "File not on disk, deleting DB entry.", player.session_speed)
                async with aiosqlite.connect(self.db_file) as db:
                     await db.execute("DELETE FROM files WHERE id=?", (file_id,)); await db.commit()
                await utils.bbs_print(r, w, "File deleted.", player.session_speed)
            else: await utils.bbs_print(r, w, "File ID not found.", player.session_speed)
        else: await utils.bbs_print(r, w, "Deletion cancelled.", player.session_speed)
        await utils.wait(DEFAULT_WAIT_TIME)
    
    # --- ATASCII Text Editor ---
    async def run_text_editor(self, player):
        """Provides a simple line-based text editor for SysOps."""
        w, r = player.writer, player.reader
        while True:
            await utils.bbs_print(r, w, utils.CLEAR_SCREEN, player.session_speed)
            await utils.bbs_print(r, w, "--- ATASCII Text Editor ---", player.session_speed, inverse=True)
            await utils.bbs_print(r, w, "(E)dit / Create File", player.session_speed)
            await utils.bbs_print(r, w, "(L)ist Files", player.session_speed)
            await utils.bbs_print(r, w, "(V)iew File", player.session_speed)
            await utils.bbs_print(r, w, "(Q)uit to SysOp Menu", player.session_speed)
            choice = (await utils.prompt_for_input(r, w, "[SysOp/Editor] > ", player.session_speed)).lower()

            if choice == 'l':
                await utils.bbs_print(r, w, f"\n--- Files in {FILE_DIR} ---", player.session_speed)
                try:
                    files = [f for f in os.listdir(FILE_DIR) if os.path.isfile(os.path.join(FILE_DIR, f))]
                    if not files:
                        await utils.bbs_print(r, w, "No files found.", player.session_speed)
                    else:
                        for filename in sorted(files):
                            await utils.bbs_print(r, w, f"- {filename}", player.session_speed)
                except FileNotFoundError:
                    await utils.bbs_print(r, w, f"Directory '{FILE_DIR}' not found.", player.session_speed)
                await utils.prompt_for_enter(r, w, player.session_speed)

            elif choice == 'v':
                filename = await utils.prompt_for_input(r, w, "Filename to view: ", player.session_speed)
                filepath = os.path.join(FILE_DIR, filename)
                if not os.path.exists(filepath):
                    await utils.bbs_print(r, w, "File not found.", player.session_speed)
                else:
                    await utils.bbs_print(r, w, f"\n--- Contents of {filename} ---", player.session_speed, inverse=True)
                    with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
                        for line in f:
                            await utils.bbs_print(r, w, line.strip('\n\r'), player.session_speed)
                    await utils.bbs_print(r, w, "--- End of File ---", player.session_speed, inverse=True)
                await utils.prompt_for_enter(r, w, player.session_speed)

            elif choice == 'e':
                filename = await utils.prompt_for_input(r, w, "Filename to edit: ", player.session_speed)
                await self._edit_file_loop(player, filename)

            elif choice == 'q':
                break

    async def _edit_file_loop(self, player, filename):
        """The actual line-editor loop."""
        w, r = player.writer, player.reader
        filepath = os.path.join(FILE_DIR, filename)
        lines = []
        if os.path.exists(filepath):
            try:
                with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
                    lines = [line.strip('\n\r') for line in f.readlines()]
                await utils.bbs_print(r, w, f"Loaded {len(lines)} lines from '{filename}'.", player.session_speed)
            except (OSError, FileNotFoundError) as e:
                await utils.bbs_print(r, w, f"Error loading file: {e}", player.session_speed)
                await utils.wait(2)
                return

        await utils.bbs_print(r, w, "\n--- Starting Editor ---", player.session_speed)
        await utils.bbs_print(r, w, "Enter text line by line. Type '/s' to save or '/q' to quit.", player.session_speed)
        
        line_num = len(lines)
        while True:
            line_num += 1
            prompt = f"{line_num:03d}> "
            line = await utils.prompt_for_input(r, w, prompt, player.session_speed)

            if line.lower() == '/s':
                try:
                    with open(filepath, 'w', encoding='utf-8') as f:
                        for l in lines:
                            f.write(l + '\n')
                    await utils.bbs_print(r, w, f"File '{filename}' saved successfully.", player.session_speed)
                except OSError as e:
                    await utils.bbs_print(r, w, f"Error saving file: {e}", player.session_speed)
                await utils.wait(DEFAULT_WAIT_TIME)
                break 
            
            elif line.lower() == '/q':
                await utils.bbs_print(r, w, "Quitting without saving.", player.session_speed)
                await utils.wait(DEFAULT_WAIT_TIME)
                break
            
            else:
                lines.append(line)
