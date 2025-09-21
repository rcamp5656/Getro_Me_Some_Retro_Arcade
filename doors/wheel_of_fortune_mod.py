# --- File: doors/wheel_of_fortune_mod.py ---
import asyncio
import random
import textwrap
import string
import os
from utils import atascii_mod as utils
import wof_intermission 
from .shared_word_list import WORD_LIST 

PUZZLE_FILE = "wheel_puzzles.txt"

class TurnManager:
    """Manages the turn order for active players."""
    def __init__(self, player_ids):
        self.player_ids = list(player_ids)
        self.current_turn_index = 0
        self.current_player_id = self.player_ids[0] if self.player_ids else None
    def next_turn(self):
        if not self.player_ids: return
        self.current_turn_index = (self.current_turn_index + 1) % len(self.player_ids)
        self.current_player_id = self.player_ids[self.current_turn_index]
    def remove_player(self, player_id):
        if player_id in self.player_ids:
            if self.player_ids.index(player_id) < self.current_turn_index: self.current_turn_index -= 1
            self.player_ids.remove(player_id)
            if not self.player_ids: self.current_player_id = None
            else:
                self.current_turn_index %= len(self.player_ids)
                self.current_player_id = self.player_ids[self.current_turn_index]

class GameState:
    """Manages the Wheel of Fortune game."""
    def __init__(self, players, player_readers):
        self.players, self.player_readers = players, player_readers
        self.active_players = list(players.keys())
        self.player_map = {pid: i+1 for i, pid in enumerate(self.active_players)}
        self.game_over = False; self.game_over_message = ""

        # --- 6-PLAYER MINIMUM CHECK ---
        if len(self.active_players) < 6:
            self.game_over = True
            self.game_over_message = "Not enough players to start. A minimum of 6 is required. Please try again for the next game!"
        
        self.is_single_player = len(self.active_players) == 1
        if self.is_single_player and not self.game_over:
            for i in range(5): # Add 5 Bots to meet the 6 player count
                bot_id = f"Bot_{i+1}"
                self.players[bot_id] = None; self.player_readers[bot_id] = None
                self.active_players.append(bot_id)
                self.player_map[bot_id] = len(self.active_players)
        
        self.turn_manager = TurnManager(self.active_players)
        
        self.puzzles = []
        self._generate_puzzles_from_shared_list()
        self._load_puzzles_from_file()

        self.wheel = [500, 600, 700, 800, 900, 1000, 2500, "BANKRUPT", "LOSE A TURN"]
        self.vowels = "AEIOU"; self.consonants = "BCDFGHJKLMNPQRSTVWXYZ"
        
        self.player_wallets = {pid: 0 for pid in self.active_players}
        self.alliances = {pid: set() for pid in self.active_players}
        self.alliance_requests = {pid: set() for pid in self.active_players}
        
        self.current_spin_value = None; self.letters_guessed = []
        if not self.game_over:
            self._setup_new_puzzle()

    def _generate_puzzles_from_shared_list(self):
        """Uses the imported WORD_LIST to create a large default puzzle library."""
        tech_keywords = ["ATARI", "BBS", "MODEM", "COMPUTER", "NETWORK", "ASCII", "SERVER", "CLIENT"]
        movie_keywords = ["GOONIES", "GREMLINS", "GHOSTBUSTERS", "FERRIS BUELLER", "RAMBO", "ROCKY"]
        music_keywords = ["WALKMAN", "BOOMBOX", "CASSETTE", "SYNTHPOP", "MADONNA", "JOURNEY", "QUEEN"]
        for phrase in WORD_LIST:
            category = "Phrase"
            if any(keyword in phrase for keyword in tech_keywords): category = "Tech & Computers"
            elif any(keyword in phrase for keyword in movie_keywords): category = "80s Movies"
            elif any(keyword in phrase for keyword in music_keywords): category = "80s Music"
            self.puzzles.append({"category": category, "puzzle": phrase})

    def _load_puzzles_from_file(self):
        if not os.path.exists(PUZZLE_FILE): return
        try:
            with open(PUZZLE_FILE, 'r') as f:
                for line in f:
                    if ':' in line:
                        category, puzzle = line.strip().split(':', 1)
                        if category and puzzle:
                            self.puzzles.append({"category": category.strip(), "puzzle": puzzle.strip()})
        except Exception as e:
            print(f"Error loading puzzle file: {e}")
    def _setup_new_puzzle(self):
        if not self.puzzles: self.game_over=True; self.game_over_message="No puzzles loaded!"; return
        puzzle_data = random.choice(self.puzzles)
        self.category = puzzle_data["category"]; self.solution = puzzle_data["puzzle"].upper()
        self.revealed_puzzle = ""
        for char in self.solution:
            if char in string.ascii_uppercase: self.revealed_puzzle += "_"
            else: self.revealed_puzzle += char
    def _format_and_paginate(self, text, line_width=35, page_height=22):
        if not isinstance(text, str): text = str(text)
        all_formatted_lines = []; original_lines = text.split('\n')
        for line in original_lines:
            wrapped = textwrap.wrap(line, width=line_width, replace_whitespace=False, drop_whitespace=False)
            if not wrapped: wrapped.append('')
            for sub_line in wrapped:
                if len(sub_line) < 30: all_formatted_lines.append(sub_line + chr(155))
                else: all_formatted_lines.append(f" {sub_line.ljust(line_width)} ")
        return ["\n".join(all_formatted_lines[i:i+page_height]) for i in range(0, len(all_formatted_lines), page_height)] or ['']
    async def _wait_for_key(self, writer, reader, page_num, total_pages):
        await utils.get_input_socket(reader, writer, f" --- Press Enter for More ({page_num}/{total_pages}) --- ")
    async def _display_text(self, writer, reader, text, inverse=False):
        if writer.is_closing(): return
        pages = self._format_and_paginate(text)
        for i, page in enumerate(pages):
            utils.write_line_socket(writer, page, inverse)
            if i < len(pages) - 1: await self._wait_for_key(writer, reader, i + 1, len(pages))
    def _format_prompt(self, text):
        if len(text) < 30: return text + chr(155)
        return f" {text.ljust(35)} "
    async def broadcast(self, message, inverse=False, delay=0.5):
        if delay > 0: await asyncio.sleep(delay)
        display_tasks = []
        for pid in self.active_players:
            writer, reader = self.players.get(pid), self.player_readers.get(pid)
            if writer and not writer.is_closing() and reader:
                task = asyncio.create_task(self._display_text(writer, reader, message, inverse))
                display_tasks.append(task)
        if display_tasks: await asyncio.gather(display_tasks)
    def is_game_over(self): return self.game_over
    def get_status_for_player(self, player_id):
        status = f"Category: {self.category}\n"
        puzzle_lines = textwrap.wrap(self.revealed_puzzle, width=14)
        for i, line in enumerate(puzzle_lines): status += f"| {line.center(14)} |\n" if i < len(puzzle_lines) - 1 else f"| {line.ljust(14)} |\n"
        status += "\n--- SCORES ---\n"
        for pid in self.active_players:
            turn_indicator = "<--" if pid == self.turn_manager.current_player_id else ""
            status += f"Player {self.player_map[pid]} ({pid[:6]}): ${self.player_wallets[pid]} {turn_indicator}\n"
        if not self.is_single_player:
            ally_nums = [str(self.player_map[ally_id]) for ally_id in self.alliances[player_id]]
            if ally_nums: status += f"Allies: Player {', '.join(ally_nums)}\n"
        status += f"\nUsed Letters: {' '.join(sorted(self.letters_guessed))}"
        return status
    def _reveal_letter(self, letter):
        count = 0; new_revealed = list(self.revealed_puzzle)
        for i, char in enumerate(self.solution):
            if char.upper() == letter.upper(): new_revealed[i] = char; count += 1
        self.revealed_puzzle = "".join(new_revealed); self.letters_guessed.append(letter.upper()); return count
    def _get_bot_action(self, bot_id):
        revealed_count = sum(1 for char in self.revealed_puzzle if char != '_')
        total_letters = sum(1 for char in self.solution if char in string.ascii_uppercase)
        if (total_letters - revealed_count) < 3 and random.random() < 0.75: return f"solve {self.solution}"
        if self.player_wallets[bot_id] >= 250:
            missing_vowels = [v for v in self.vowels if v not in self.letters_guessed]
            if missing_vowels and random.random() < 0.5: return f"buy {random.choice(missing_vowels)}"
        return "spin"
    def process_command(self, player_id, command_str):
        parts = command_str.lower().split(); verb, args = (parts[0], parts[1:]) if parts else ('', [])
        if verb in ['ally', 'betray']:
            if self.is_single_player: return ["Alliances are not available in single-player mode."]
            if not args: return [f"Who do you want to {verb}? (e.g., {verb} 2)"]
            try: target_num = int(args[0]); target_id = next((pid for pid, num in self.player_map.items() if num == target_num), None)
            except (ValueError, IndexError): return ["Invalid player number."]
            if not target_id or target_id not in self.active_players: return ["Invalid player number."]
            if target_id == player_id: return [f"You can't {verb} yourself."]
            if verb == 'ally':
                if target_id in self.alliances[player_id]: return ["You are already allied."]
                if player_id in self.alliance_requests[target_id]:
                    self.alliances[player_id].add(target_id); self.alliances[target_id].add(player_id); self.alliance_requests[target_id].remove(player_id)
                    return [f"An alliance is formed between Player {self.player_map[player_id]} and Player {self.player_map[target_id]}!"]
                else: self.alliance_requests[player_id].add(target_id); return [f"Player {self.player_map[player_id]} sends an alliance request to Player {self.player_map[target_id]}."]
            if verb == 'betray':
                if target_id not in self.alliances[player_id]: return ["You aren't allied with them."]
                self.alliances[player_id].remove(target_id); self.alliances[target_id].remove(player_id)
                return [f"Player {self.player_map[player_id]} has betrayed Player {self.player_map[target_id]}!"]
        if verb == "solve":
            guess = " ".join(args).upper()
            if guess == self.solution.upper():
                self.game_over = True; winner_name = f"Player {self.player_map[player_id]} ({player_id[:6]})"
                if not self.is_single_player and self.alliances[player_id]:
                    ally_names = [f"Player {self.player_map[pid]}" for pid in self.alliances[player_id]]
                    self.game_over_message = f"{winner_name} and their allies ({', '.join(ally_names)}) have solved the puzzle!"
                else: self.game_over_message = f"{winner_name} solves the puzzle!"
                return [f"That is correct! The puzzle was: {self.solution}"]
            else: self.turn_manager.next_turn(); return [f"That is incorrect. The turn passes to Player {self.player_map[self.turn_manager.current_player_id]}."]
        if verb == "buy" and args:
            vowel = args[0].upper()
            if vowel not in self.vowels: return ["That is not a vowel."]
            if vowel in self.letters_guessed: return [f"The letter {vowel} has already been guessed."]
            if self.player_wallets[player_id] < 250: return ["You need $250 to buy a vowel."]
            self.player_wallets[player_id] -= 250; count = self._reveal_letter(vowel)
            if count > 0: return [f"Vanna reveals {count} {vowel}'s. You may continue your turn."]
            else: return [f"Vanna checks the board... no {vowel}'s. You may continue your turn."]
        return ["Invalid command. Try spin, buy <vowel>, or solve <phrase>."]

    async def run_game(self):
        if self.is_game_over(): await self.broadcast(self.game_over_message, inverse=True); return
        await self.broadcast("Welcome to the Wheel of Fortune!")
        while not self.is_game_over():
            player_id = self.turn_manager.current_player_id
            writer, reader = self.players.get(player_id), self.player_readers.get(player_id)
            if self.is_single_player and player_id.startswith("Bot_"):
                await asyncio.sleep(1.5); await self.broadcast(f"It is now Player {self.player_map[player_id]}'s turn...")
                action = self._get_bot_action(player_id)
                await self.broadcast(f"Player {self.player_map[player_id]} decides to... {action.split(' ')[0]}!");
                result_messages = self.process_command(player_id, action)
                await self.broadcast("\n".join(result_messages))
                if not self.is_game_over() and "incorrect" in " ".join(result_messages): self.turn_manager.next_turn()
                continue
            if writer.is_closing():
                if player_id in self.active_players: self.active_players.remove(player_id)
                self.turn_manager.remove_player(player_id)
                await self.broadcast(f"Player {self.player_map[player_id]} has left the game.", inverse=True)
                if not self.turn_manager.player_ids: self.game_over = True; self.game_over_message = "All players have left."
                continue
            await self._display_text(writer, reader, self.get_status_for_player(player_id))
            prompt = self._format_prompt(f"Player {self.player_map[player_id]}, your turn > ")
            command_str = await utils.get_input_socket(reader, writer, prompt)
            if command_str.lower().startswith("spin"):
                spin_result = random.choice(self.wheel)
                await self.broadcast(f"Player {self.player_map[player_id]} spins... {spin_result}!", inverse=True)
                if spin_result == "BANKRUPT": self.player_wallets[player_id] = 0; self.turn_manager.next_turn()
                elif spin_result == "LOSE A TURN": self.turn_manager.next_turn()
                else:
                    self.current_spin_value = spin_result
                    c_prompt = self._format_prompt("Guess a consonant: ")
                    guess = await utils.get_input_socket(reader, writer, c_prompt)
                    guess = guess.upper()
                    if len(guess) != 1 or guess not in self.consonants: await self.broadcast("Invalid consonant. You lose your turn."); self.turn_manager.next_turn()
                    elif guess in self.letters_guessed: await self.broadcast(f"{guess} has already been used. You lose your turn."); self.turn_manager.next_turn()
                    else:
                        count = self._reveal_letter(guess)
                        if count > 0:
                            winnings = count * self.current_spin_value; self.player_wallets[player_id] += winnings
                            await self.broadcast(f"Vanna walks to the board to reveal {count} {guess}'s! You earn ${winnings}.")
                        else: await self.broadcast(f"Vanna checks the board... sorry, no {guess}'s."); self.turn_manager.next_turn()
            else:
                result_messages = self.process_command(player_id, command_str)
                await self.broadcast("\n".join(result_messages))
        
        if "solves the puzzle" in self.game_over_message:
            await self.broadcast("Vanna applauds the winner(s)!")
        await wof_intermission.run_intermission(self)