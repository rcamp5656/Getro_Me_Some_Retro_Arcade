# --- File: doors/cypher_wars.py (Upgraded with Level 10 OTP Challenge & Full Word List) ---
import asyncio
import sqlite3
import random
import string
import textwrap
from utils import general_translator_mod as utils
from utils import log_utils
from .shared_word_list import WORD_LIST # <-- NOW IMPORTED

# ==============================================================================
# CIPHER LOGIC
# ==============================================================================
JOINERS = ["AND", "OR", "PLUS", "MINUS", "WITH"]
CIPHERS = ["caesar", "atbash", "a1z26"]
DB_FILE = "bbs.sqlite"

def caesar_cipher(text, shift):
    """Encodes text using a Caesar cipher."""
    alphabet = string.ascii_uppercase
    shifted_alphabet = alphabet[shift:] + alphabet[:shift]
    table = str.maketrans(alphabet, shifted_alphabet)
    return text.upper().translate(table)

def atbash_cipher(text):
    """Encodes text using the Atbash cipher (reverse alphabet)."""
    alphabet = string.ascii_uppercase
    reverse_alphabet = alphabet[::-1]
    table = str.maketrans(alphabet, reverse_alphabet)
    return text.upper().translate(table)

def a1z26_cipher(text):
    """Encodes text using the A1Z26 (letter-to-number) cipher."""
    result = []
    for char in text.upper().replace(' ', ''):
        if 'A' <= char <= 'Z':
            result.append(str(ord(char) - ord('A') + 1))
    return "-".join(result)

def generate_puzzle(level):
    """Generates a new puzzle based on the player's level."""
    single_words = [w for w in WORD_LIST if ' ' not in w]
    num_words = min(1 + level // 3, 5)
    words = random.sample(WORD_LIST, num_words)
    encoded_parts, cipher_keys = [], []
    for i, word in enumerate(words):
        available_ciphers = CIPHERS if ' ' not in word else ["caesar", "atbash"]
        cipher_type = random.choice(available_ciphers)
        if cipher_type == "caesar":
            shift = random.randint(1, 25)
            encoded_parts.append(caesar_cipher(word, shift))
            cipher_keys.append(f"WORD {i+1}: SHIFT-{shift}")
        elif cipher_type == "atbash":
            encoded_parts.append(atbash_cipher(word))
            cipher_keys.append(f"WORD {i+1}: REVERSE")
        elif cipher_type == "a1z26":
            encoded_parts.append(a1z26_cipher(word))
            cipher_keys.append(f"WORD {i+1}: A1Z26")
    solution = " ".join(words)
    puzzle_str = f" {random.choice(JOINERS)} ".join(encoded_parts)
    return puzzle_str, solution, cipher_keys
    
def one_time_pad_cipher(message, key):
    """Encrypts a message using a key of the same length with modular addition."""
    encrypted_chars = []
    for i in range(len(message)):
        if message[i] == ' ':
            encrypted_chars.append(' ')
            continue
        msg_val = ord(message[i]) - ord('A')
        key_val = ord(key[i]) - ord('A')
        encrypted_val = (msg_val + key_val) % 26
        encrypted_chars.append(chr(encrypted_val + ord('A')))
    return "".join(encrypted_chars)

# ==============================================================================
# GAME STATE CLASS
# ==============================================================================
class GameState:
    # ... (The entire GameState class remains unchanged from the previous version)
    def __init__(self, writers, readers, participants):
        self.player = participants[0]
        self.writer = self.player.writer
        self.reader = self.player.reader
        self.session_speed = self.player.session_speed
        self.game_over_message = ""
    def _format_and_paginate(self, text, line_width=35, page_height=22):
        if not isinstance(text, str): text = str(text)
        all_formatted_lines = []
        original_lines = text.split('\n')
        for line in original_lines:
            wrapped_sub_lines = textwrap.wrap(line, width=line_width, replace_whitespace=False, drop_whitespace=False)
            if not wrapped_sub_lines: wrapped_sub_lines.append('')
            for sub_line in wrapped_sub_lines:
                if len(sub_line) < 30:
                    all_formatted_lines.append(sub_line + chr(155))
                else:
                    all_formatted_lines.append(f" {sub_line.ljust(line_width)} ")
        pages = ["\n".join(all_formatted_lines[i:i + page_height]) for i in range(0, len(all_formatted_lines), page_height)]
        return pages if pages else ['']
    async def _wait_for_key(self, page_num, total_pages):
        prompt_text = f" --- Press Enter for More ({page_num}/{total_pages}) --- "
        await utils.get_input_socket(self.reader, self.writer, prompt_text, self.session_speed)
    async def _display_text(self, text, inverse=False):
        if self.writer.is_closing(): return
        pages = self._format_and_paginate(text)
        for i, page in enumerate(pages):
            utils.write_line_socket(self.writer, page, inverse)
            if i < len(pages) - 1:
                await self._wait_for_key(i + 1, len(pages))
    def _format_prompt(self, text):
        if len(text) < 30:
            return text + chr(155)
        return f" {text.ljust(35)} "
    def _db_execute(self, query, params=(), fetch=None):
        try:
            with sqlite3.connect(DB_FILE) as conn:
                c = conn.cursor()
                c.execute(query, params)
                if fetch == 'one': return c.fetchone()
                if fetch == 'all': return c.fetchall()
                conn.commit()
                return True
        except sqlite3.Error as e:
            log_utils.log_error(f"CypherWars DB Error: {e}")
            return False if fetch is None else (None if fetch == 'one' else [])
    def _ensure_db_setup(self):
        self._db_execute("CREATE TABLE IF NOT EXISTS solved_cypher_words (user_handle TEXT, solved_word TEXT, UNIQUE(user_handle, solved_word))")
    def _get_player_level(self):
        res = self._db_execute("SELECT cypher_level FROM users WHERE handle=?", (self.player.name,), fetch='one')
        return res[0] if res else 1
    def _update_player_level(self, new_level):
        return self._db_execute("UPDATE users SET cypher_level=? WHERE handle=?", (new_level, self.player.name))
    def _save_solved_words(self, solution):
        for word in solution.split():
            self._db_execute("INSERT OR IGNORE INTO solved_cypher_words (user_handle, solved_word) VALUES (?, ?)", (self.player.name, word.upper()))
    def _get_solved_words(self):
        res = self._db_execute("SELECT solved_word FROM solved_cypher_words WHERE user_handle=?", (self.player.name,), fetch='all')
        return [row[0] for row in res if ' ' not in row[0]]
    async def run_final_level(self):
        utils.write_line_socket(self.writer, utils.CLEAR_SCREEN)
        await self._display_text("--- FINAL CHALLENGE: LEVEL 10 ---", inverse=True)
        solved_words = self._get_solved_words()
        if len(solved_words) < 24:
            await self._display_text(f"Your solved word bank is insufficient. You need at least 24 unique single-word solutions. You have {len(solved_words)}.")
            self.game_over_message = f"{self.player.name} reached Level 10 but lacked sufficient solved words."
            await utils.prompt_for_enter(self.reader, self.writer, self.session_speed)
            return
        await self._display_text("You must solve 12 consecutive One-Time Pad ciphers from your own solved word bank.")
        await utils.prompt_for_enter(self.reader, self.writer, self.session_speed)
        words_by_len = {}
        for word in set(solved_words): words_by_len.setdefault(len(word), []).append(word)
        for i in range(1, 13):
            await self._display_text(f"\n--- Puzzle {i} of 12 ---")
            possible_lengths = [l for l, w in words_by_len.items() if len(w) >= 2]
            if not possible_lengths:
                await self._display_text("Error: Could not generate a valid puzzle from your word bank.")
                self.game_over_message = "Failed Level 10 due to insufficient word variety."; return
            chosen_len = random.choice(possible_lengths)
            message, key = random.sample(words_by_len[chosen_len], 2)
            encrypted_message = one_time_pad_cipher(message, key)
            await self._display_text(f"ENCRYPTED: {encrypted_message}"); await self._display_text(f"KEY      : {key}")
            prompt = self._format_prompt("DECRYPTED MESSAGE: ")
            answer = await utils.prompt_for_input(self.reader, self.writer, prompt, self.session_speed)
            if not answer or answer.upper() != message:
                await self._display_text("\nINCORRECT. Connection traced. Challenge failed.", inverse=True)
                await self._display_text(f"The correct message was: {message}")
                self.game_over_message = f"{self.player.name} failed the final challenge on puzzle {i}."; return
        await self._display_text("\n--- CHALLENGE COMPLETE ---", inverse=True)
        await self._display_text("You are a true Cypher Master!")
        self.game_over_message = f"{self.player.name} has completed Cypher Wars and become a Cypher Master!"
        self._update_player_level(99)
    async def run_game(self):
        self._ensure_db_setup()
        player_level = self._get_player_level()
        if player_level >= 10:
            await self.run_final_level()
            await utils.prompt_for_enter(self.reader, self.writer, self.session_speed)
            return
        utils.write_line_socket(self.writer, utils.CLEAR_SCREEN)
        await self._display_text("--- Welcome to Cypher Wars 2045 ---", inverse=True)
        await self._display_text(f"Your current security clearance is: LEVEL {player_level}")
        await self._display_text("Decode the transmission to increase your clearance.")
        puzzle, solution, keys = generate_puzzle(player_level)
        await self._display_text("\nINCOMING ENCRYPTED TRANSMISSION:")
        await self._display_text(puzzle, inverse=True)
        await self._display_text("\n--- CIPHER KEY ---"); await self._display_text("\n".join(keys))
        prompt = self._format_prompt("Enter decoded phrase: ")
        answer = await utils.prompt_for_input(self.reader, self.writer, prompt, self.session_speed)
        if answer and answer.upper() == solution:
            self._save_solved_words(solution)
            new_level = player_level + 1
            self._update_player_level(new_level)
            await self._display_text("\nCORRECT! Security clearance increased!", inverse=True)
            self.game_over_message = f"{self.player.name} was promoted to Cypher Level {new_level}."
        else:
            await self._display_text("\nINCORRECT. The correct phrase was:", inverse=True)
            await self._display_text(solution)
            self.game_over_message = f"{self.player.name} failed to solve a Level {player_level} puzzle."
        await utils.prompt_for_enter(self.reader, self.writer, self.session_speed, prompt="\nPress [Enter] to return to the arcade...")