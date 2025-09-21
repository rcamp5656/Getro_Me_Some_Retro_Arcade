
# C:\Getro_Me_Some_Retro_Arcade\utils\message_mod.py

import aiosqlite
import textwrap
import asyncio
from . import general_translator_mod as translator
from . import log_utils

DB_FILE = None
PAUSE_DURATION = 1.5
LINE_WRAP_LENGTH = 39
MESSAGE_LINE_LENGTH = 40
PAGE_SIZE = 10

def init_message_mod(db_file):
    global DB_FILE
    DB_FILE = db_file

class MessageManager:
    """Handles all user-to-user messaging and forum functionality."""
    def __init__(self, db_file, players_dict, find_player_func):
        self.db_file = db_file
        self.players = players_dict
        self.find_player = find_player_func
        self.current_public_forum = 1
        
    async def _ensure_db_setup(self):
        """Ensures the 'messages' table exists in the database."""
        async with aiosqlite.connect(self.db_file) as db:
            await db.execute('''
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY, sender TEXT, recipient TEXT, subject TEXT,
                    body TEXT, timestamp DATETIME DEFAULT CURRENT_TIMESTAMP, is_read INTEGER DEFAULT 0
                )''')
            await db.execute('CREATE INDEX IF NOT EXISTS idx_messages_recipient ON messages (recipient)')
            await db.commit()

    async def run_message_menu(self, player):
        """Main menu loop for the message system."""
        await self._ensure_db_setup()
        while True:
            unread_count = await self._get_unread_count(player.username)
            await translator.bbs_print(player, translator.CLEAR_SCREEN, 0)
            await translator.bbs_print(player, "--- ATASCII Mail ---", 0)
            await translator.bbs_print(player, f"You have {unread_count} unread private messages.", 0)
            await translator.bbs_print(player, f"You are in Forum #{self.current_public_forum}", 0)
            await translator.bbs_print(player, "", 0)
            await translator.bbs_print(player, "(R)ead Private Messages", 0)
            await translator.bbs_print(player, "(V)iew Public Forum", 0)
            await translator.bbs_print(player, "(S)end Message", 0)
            await translator.bbs_print(player, "(J)oin Forum", 0)
            await translator.bbs_print(player, "(Q)uit to Main Arcade", 0)
            
            choice = await translator.read_line(player, "\rYour choice: ")
            if not choice: continue

            choice = choice.lower()
            if choice == 'r':
                await self._run_read_menu(player)
            elif choice == 'v':
                await self._run_read_menu(player, is_public=True)
            elif choice == 's':
                await self._run_send_menu(player)
            elif choice == 'j':
                await self._join_forum(player)
            elif choice == 'q':
                break

    async def _get_unread_count(self, recipient_name):
        """Counts the number of unread messages for a specific user."""
        async with aiosqlite.connect(self.db_file) as db:
            async with db.execute("SELECT COUNT(*) FROM messages WHERE recipient=? AND is_read=0", (recipient_name,)) as cursor:
                row = await cursor.fetchone()
                return row[0] if row else 0

    async def _run_read_menu(self, player, is_public=False):
        """Displays a user's messages and allows them to read one with pagination and deletion."""
        current_page = 0
        while True:
            await translator.bbs_print(player, translator.CLEAR_SCREEN, 0)
            
            offset = current_page * PAGE_SIZE
            async with aiosqlite.connect(self.db_file) as db:
                db.row_factory = aiosqlite.Row
                recipient = f"forum-{self.current_public_forum}" if is_public else player.username
                messages = await db.execute("SELECT id, sender, subject, timestamp, is_read FROM messages WHERE recipient=? ORDER BY timestamp DESC LIMIT ? OFFSET ?", (recipient, PAGE_SIZE + 1, offset)).fetchall()
            
            has_more = len(messages) > PAGE_SIZE
            if has_more: messages.pop()

            if not messages and current_page > 0:
                await translator.bbs_print(player, "\rNo more messages on this page.", 0)
                await translator.prompt_for_enter(player)
                current_page -= 1
                continue
            elif not messages and current_page == 0:
                await translator.bbs_print(player, "\rThere are no messages in this section.", 0)
                await translator.prompt_for_enter(player)
                return

            menu_title = f"--- Forum #{self.current_public_forum} ---" if is_public else "--- Your Messages ---"
            await translator.bbs_print(player, menu_title, 0)
            
            for i, msg in enumerate(messages, offset + 1):
                status = " " if msg['is_read'] else "*"
                await translator.bbs_print(player, f"{status} {i}. From: {msg['sender']:<15} Subj: {msg['subject']}", 0)

            await translator.bbs_print(player, "", 0)
            page_info = f"Page {current_page + 1}"
            if current_page > 0: page_info += " (P)rev"
            if has_more: page_info += " (N)ext"
            await translator.bbs_print(player, page_info, 0)
            
            choice_str = await translator.read_line(player, "\rEnter # to read, (Q)uit, (D)elete, or navigate: ")
            if not choice_str: continue

            choice_parts = choice_str.lower().split()
            verb = choice_parts[0] if choice_parts else ''

            if verb.isdigit() and 1 <= int(verb) <= offset + len(messages):
                msg_index_to_read = int(verb) - (offset + 1)
                if 0 <= msg_index_to_read < len(messages):
                    full_msg = messages[msg_index_to_read]
                    
                    if not is_public:
                        async with aiosqlite.connect(self.db_file) as db:
                            await db.execute("UPDATE messages SET is_read=1 WHERE id=?", (full_msg['id'],))
                            await db.commit()

                    await self._display_full_message(player, full_msg)
                else:
                    await _display_error_and_pause(player, "Invalid message number.")
            
            elif verb == 'n' and has_more:
                current_page += 1
            elif verb == 'p' and current_page > 0:
                current_page -= 1
            elif verb == 'd' and len(choice_parts) > 1:
                msg_num_to_delete = int(choice_parts[1]) if choice_parts[1].isdigit() else -1
                if 1 <= msg_num_to_delete <= offset + len(messages):
                    msg_index_to_delete = msg_num_to_delete - (offset + 1)
                    await self._delete_message(player, messages[msg_index_to_delete]['id'])
            elif verb == 'q':
                break
            else:
                await _display_error_and_pause(player, "Invalid command.")

    async def _delete_message(self, player, message_id):
        """Deletes a message if the user is the sender or a SysOp."""
        async with aiosqlite.connect(self.db_file) as db:
            db.row_factory = aiosqlite.Row
            msg_record = await db.execute("SELECT sender FROM messages WHERE id=?", (message_id,)).fetchone()
            
            if not msg_record:
                await _display_error_and_pause(player, "Message not found.")
                return

            if player.username == msg_record['sender'] or player.access_level >= 100:
                await db.execute("DELETE FROM messages WHERE id=?", (message_id,))
                await db.commit()
                await translator.bbs_print(player, "Message deleted successfully.", 0)
                log_utils.log_message(f"MESSAGE: {player.username} deleted message {message_id}")
            else:
                await _display_error_and_pause(player, "You do not have permission to delete this message.")
            
            await translator.wait(PAUSE_DURATION)

    async def _display_full_message(self, player, full_msg):
        """Helper to display a formatted message."""
        await translator.bbs_print(player, translator.CLEAR_SCREEN, 0)
        await translator.bbs_print(player, f"From:    {full_msg['sender']}", 0)
        await translator.bbs_print(player, f"Subject: {full_msg['subject']}", 0)
        await translator.bbs_print(player, f"Sent:    {full_msg['timestamp']}", 0)
        await translator.bbs_print(player, "-" * MESSAGE_LINE_LENGTH, 0)
        
        wrapped_body = textwrap.fill(full_msg['body'], width=MESSAGE_LINE_LENGTH, subsequent_indent="")
        for line in wrapped_body.splitlines():
            await translator.bbs_print(player, line, 0)
        
        await translator.prompt_for_enter(player)
        

    async def _run_send_menu(self, player):
        """Guides the user through sending a message."""
        recipient_name = await translator.read_line(player, "Send to a specific handle, or type 'forum' for public: ")
        if not recipient_name: return

        if recipient_name.lower() == 'forum':
            recipient = f"forum-{self.current_public_forum}"
        else:
            recipient = recipient_name
            found_player = self.find_player(recipient_name)
            if not found_player:
                await _display_error_and_pause(player, "No user with that handle exists.")
                return
            
        subject = await translator.read_line(player, "Subject: ")
        await translator.bbs_print(player, "Enter message body. Type /s on a new line to send.", 0)
        
        message_body = await _get_message_body(player)
        
        async with aiosqlite.connect(self.db_file) as db:
            await db.execute("INSERT INTO messages (sender, recipient, subject, body) VALUES (?, ?, ?, ?)",
                             (player.username, recipient, subject, message_body))
            await db.commit()
        
        await translator.bbs_print(player, "Message sent!", 0)
        log_utils.log_message(f"MESSAGE: {player.username} sent a message to {recipient}")
        await translator.prompt_for_enter(player)

    async def _join_forum(self, player):
        """Allows the user to join a specific public forum."""
        forum_id_str = await translator.read_line(player, f"Enter a forum number (1-20000): ")

        if forum_id_str.isdigit():
            forum_id = int(forum_id_str)
            if 1 <= forum_id <= 20000:
                self.current_public_forum = forum_id
                await translator.bbs_print(player, f"You have joined Forum #{forum_id}.", 0)
            else:
                await translator.bbs_print(player, "Invalid forum number. Please enter a number between 1 and 20000.", 0)
        else:
            await translator.bbs_print(player, "Invalid input. Please enter a number.", 0)
        await translator.prompt_for_enter(player)


async def _get_message_body(player):
    """
    Handles user input for a message body.
    """
    full_body = ""
    while True:
        line = await translator.read_line(player, "> ")
        if line and line.strip().lower() == '/s':
            break
        if line:
            full_body += line + '\n'
    return full_body

async def _display_error_and_pause(player, message):
    await translator.bbs_print(player, translator.CLEAR_SCREEN, 0)
    await translator.bbs_print(player, message, 0)
    await translator.wait(PAUSE_DURATION)