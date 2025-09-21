# --- File: doors/dunk_the_sysop_mod.py ---
import asyncio
import random
import textwrap
from utils import atascii_mod as utils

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
    """Manages the Dunk The Sysop game."""
    def __init__(self, players, player_readers):
        self.players, self.player_readers = players, player_readers
        self.active_players = list(players.keys())
        self.player_map = {pid: i+1 for i, pid in enumerate(self.active_players)}
        self.game_over = False; self.game_over_message = ""

        # --- MULTIPLAYER ONLY CHECK ---
        if len(self.active_players) < 2:
            self.game_over = True
            self.game_over_message = "Dunk The Sysop requires at least 2 players to start."
            return

        self.turn_manager = TurnManager(self.active_players)
        
        self.sysop_names = ["Gandalf", "The Woz", "Captain Crunch", "Acid Burn", "Crash Override", "The Phantom Phreak", "Knight Lightning"]
        self.taunts = [
            "You throw like my grandmother!", "Is that a throw or are you waving hello?",
            "My modem is faster than that pitch!", "You couldn't hit a 2400 baud carrier signal!",
            "I've seen better aim on a dot-matrix printer!", "Come on, I'm getting bored up here!"
        ]
        
        self.player_scores = {pid: 0 for pid in self.active_players}
        self.total_rounds = 10
        self.current_round = 1
        
        self.throw_scale = 100
        self.target_size = 20 # Initial size of the target
        self.target_min = 0
        self.target_max = 0
        
        self.current_sysop = random.choice(self.sysop_names)
        self._set_new_target()

    def _set_new_target(self):
        """Sets a new random target range."""
        # Ensure target size is an integer
        self.target_size = int(self.target_size)
        start_point = random.randint(1, self.throw_scale - self.target_size)
        self.target_min = start_point
        self.target_max = start_point + self.target_size

    # --- FORMATTING AND PAGINATION HELPERS ---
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

    # --- GAME LOGIC ---
    def is_game_over(self): return self.game_over

    def get_status_for_player(self, player_id):
        status = f"--- ROUND {self.current_round} of {self.total_rounds} ---\n"
        status += f"The notorious SysOp '{self.current_sysop}' is on the dunk tank!\n"
        status += f"The target button is getting smaller!\n\n"
        status += "--- SCOREBOARD ---\n"
        for pid, score in self.player_scores.items():
            turn_indicator = "<--" if pid == self.turn_manager.current_player_id else ""
            status += f"Player {self.player_map[pid]} ({pid[:6]}): {score} Dunks {turn_indicator}\n"
        status += f"\n'{self.current_sysop}' taunts you: '{random.choice(self.taunts)}'"
        return status
        
    def process_throw(self, player_id, throw_str):
        """Processes a player's throw."""
        try:
            throw_value = int(throw_str)
            if not 1 <= throw_value <= self.throw_scale:
                return ["You threw the ball out of the park! What a waste. You lose your turn."], False
        except (ValueError, TypeError):
            return ["That's not even a number! You lose your turn for trying to cheat."], False

        if self.target_min <= throw_value <= self.target_max:
            # It's a HIT!
            self.player_scores[player_id] += 1
            dunked_sysop = self.current_sysop
            
            # Increase difficulty
            self.target_size = max(5, self.target_size * 0.9) # Shrink target by 10%
            
            # Get a new SysOp
            self.current_sysop = random.choice([s for s in self.sysop_names if s != dunked_sysop])
            
            # Set a new target for the next player
            self._set_new_target()
            
            return [f"*** SPLASH! ***", f"You hit the target and dunked {dunked_sysop}!", f"The crowd goes wild! A new SysOp, '{self.current_sysop}', takes the seat."], True
        else:
            # It's a MISS!
            return [f"CLANG! A miss!", f"{self.current_sysop} points and laughs at your terrible aim."], False

    async def run_game(self):
        if self.is_game_over():
            await self.broadcast(self.game_over_message, inverse=True)
            return
            
        await self.broadcast("Welcome to DUNK THE SYSOP!", inverse=True)
        await self.broadcast("The rules are simple: hit the target, dunk the sysop. Most dunks after 10 rounds wins. Good luck!")

        while not self.is_game_over():
            player_id = self.turn_manager.current_player_id
            
            # Check if this is the start of a new round
            if self.turn_manager.current_turn_index == 0:
                await self.broadcast(f"\n--- Starting Round {self.current_round} ---", inverse=True)

            writer, reader = self.players.get(player_id), self.player_readers.get(player_id)
            if not writer or writer.is_closing():
                if player_id in self.active_players:
                    self.active_players.remove(player_id)
                    self.turn_manager.remove_player(player_id)
                    await self.broadcast(f"Player {self.player_map[player_id]} has dropped their balls and left.", inverse=True)
                if not self.active_players:
                    self.game_over = True; self.game_over_message = "Everyone left! Game over."
                    break
                self.turn_manager.next_turn()
                continue
            
            await self._display_text(writer, reader, self.get_status_for_player(player_id))
            prompt = self._format_prompt(f"Player {self.player_map[player_id]}, aim your throw (1-100): ")
            throw_str = await utils.get_input_socket(reader, writer, prompt)
            
            result_messages, was_dunk = self.process_throw(player_id, throw_str)
            
            if was_dunk:
                await self.broadcast("\n".join(result_messages), inverse=True, delay=1.5)
            else:
                await self.broadcast("\n".join(result_messages))

            # Move to next turn/round
            if self.turn_manager.current_turn_index == len(self.turn_manager.player_ids) - 1:
                self.current_round += 1

            if self.current_round > self.total_rounds:
                self.game_over = True

            self.turn_manager.next_turn()

        # Determine winner
        if not self.player_scores:
             self.game_over_message = "No players were left to claim victory."
        else:
            max_score = max(self.player_scores.values())
            winners = [pid for pid, score in self.player_scores.items() if score == max_score]
            
            if len(winners) > 1:
                winner_names = ", ".join([f"Player {self.player_map[pid]}" for pid in winners])
                self.game_over_message = f"It's a tie! {winner_names} are the joint champions with {max_score} dunks each!"
            else:
                winner_name = f"Player {self.player_map[winners[0]]}"
                self.game_over_message = f"The game is over! {winner_name} is the Grand Dunk Master with {max_score} dunks!"