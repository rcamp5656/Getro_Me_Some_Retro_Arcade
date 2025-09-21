# --- File: doors/jeopardy_mod.py ---
import asyncio
import random
import textwrap
import string
import os
from utils import atascii_mod as utils
import jeopardy_intermission
from .default_jeopardy_clues import BASE_CLUES 

CLUE_FILE = "jeopardy_clues.txt"

class TurnManager:
    # ... (TurnManager class remains unchanged)
    def __init__(self, player_ids):
        self.player_ids = list(player_ids)
    def remove_player(self, player_id):
        if player_id in self.player_ids:
            self.player_ids.remove(player_id)

class GameState:
    """Manages the Jeopardy game."""
    def __init__(self, players, player_readers):
        # ... (Initialization logic remains the same)
        self.players, self.player_readers = players, player_readers
        self.active_players = list(players.keys())
        self.player_map = {pid: i+1 for i, pid in enumerate(self.active_players)}
        self.game_over = False; self.game_over_message = ""
        if len(self.active_players) < 6:
            self.game_over = True
            self.game_over_message = "Not enough players for Jeopardy. A minimum of 6 is required."
        self.is_single_player = len(self.active_players) == 1
        if self.is_single_player and not self.game_over:
            for i in range(5):
                bot_id = f"Bot_{i+1}"
                self.players[bot_id] = None; self.player_readers[bot_id] = None
                self.active_players.append(bot_id)
                self.player_map[bot_id] = len(self.active_players)
        self.turn_manager = TurnManager(self.active_players)
        self.all_clues = {}
        self._load_clues_from_file()
        self.board = {}
        self.categories = []
        self.player_scores = {pid: 0 for pid in self.active_players}
        self.alliances = {pid: set() for pid in self.active_players}
        self.alliance_requests = {pid: set() for pid in self.active_players}
        self.player_in_control = random.choice(self.active_players)
        self.final_jeopardy_bets = {}
        self.final_jeopardy_answers = {}
        if not self.game_over:
            if not self._setup_board():
                self.game_over = True
                self.game_over_message = "Could not create a full game board from the clue dictionary. Please add more clues!"

    # --- SETUP AND DATA METHODS ---
    def _load_clues_from_file(self):
        for clue in BASE_CLUES:
            try:
                cat, val, q, a = clue.split(':', 3)
                self.all_clues.setdefault(cat, []).append({'value': int(val), 'q': q, 'a': a, 'played': False})
            except ValueError: continue
        if not os.path.exists(CLUE_FILE): return
        try:
            with open(CLUE_FILE, 'r') as f:
                for line in f:
                    if line.count(':') == 3:
                        cat, val, q, a = line.strip().split(':', 3)
                        self.all_clues.setdefault(cat, []).append({'value': int(val), 'q': q, 'a': a, 'played': False})
        except Exception as e:
            print(f"Error loading clue file: {e}")
    def _setup_board(self):
        values = [200, 400, 600, 800, 1000]
        valid_cats = [cat for cat, clues in self.all_clues.items() if all(any(c['value'] == v for c in clues) for v in values)]
        if len(valid_cats) < 6: return False
        self.categories = random.sample(valid_cats, 6)
        for cat in self.categories:
            self.board[cat] = {}
            for val in values:
                available = [c for c in self.all_clues[cat] if c['value'] == val and not c.get('boarded')]
                if available:
                    clue = random.choice(available)
                    clue['boarded'] = True
                    self.board[cat][val] = clue
        return True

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
    def get_board_display(self):
        header = "| " + " | ".join([cat[:5].center(5) for cat in self.categories]) + " |"
        board_str = header + "\n" + "-" * len(header)
        values = [200, 400, 600, 800, 1000]
        for val in values:
            row = "| "
            for cat in self.categories:
                clue = self.board.get(cat, {}).get(val)
                if clue and not clue.get('played'):
                    row += f"${str(val).ljust(4)} | "
                else: row += "---   | "
            board_str += "\n" + row
        return board_str
    def get_status_for_player(self, player_id):
        status = self.get_board_display() + "\n\n--- SCORES ---\n"
        for pid in self.active_players:
            control_indicator = "<--" if pid == self.player_in_control else ""
            status += f"Player {self.player_map[pid]} ({pid[:6]}): ${self.player_scores[pid]} {control_indicator}\n"
        if not self.is_single_player:
            ally_nums = [str(self.player_map[ally_id]) for ally_id in self.alliances[player_id]]
            if ally_nums: status += f"Allies: Player {', '.join(ally_nums)}\n"
        status += f"\nAlex: Player {self.player_map.get(self.player_in_control, '?')} has control of the board."
        return status
    def _board_is_clear(self):
        for cat in self.categories:
            for val in self.board[cat]:
                if not self.board[cat][val]['played']: return False
        return True
    async def run_game(self):
        if self.is_game_over(): await self.broadcast(self.game_over_message, inverse=True); return
        await self.broadcast("Welcome contestants, I'm Alex Trebek, and this... is... JEOPARDY!")
        
        while not self._board_is_clear() and self.active_players:
            controller_id = self.player_in_control
            writer, reader = self.players.get(controller_id), self.player_readers.get(controller_id)
            if not writer and not (self.is_single_player and controller_id.startswith("Bot_")):
                self.active_players.remove(controller_id); self.turn_manager.remove_player(controller_id)
                self.player_in_control = random.choice(self.active_players) if self.active_players else None; continue

            await self.broadcast(self.get_status_for_player(controller_id))
            
            selection_str = ""
            if self.is_single_player and controller_id.startswith("Bot_"):
                await asyncio.sleep(1.5)
                available_clues = [(c,v) for c in self.categories for v,clue in self.board[c].items() if not clue['played']]
                if not available_clues: break
                cat_name, val = random.choice(available_clues); cat_idx = self.categories.index(cat_name) + 1
                selection_str = f"{cat_idx} {val}"
                await self.broadcast(f"Alex: {controller_id[:6]} selects category {cat_idx}, value ${val}.")
            else:
                prompt = self._format_prompt(f"Player {self.player_map[controller_id]}, select a clue (e.g., 1 200): ")
                selection_str = await utils.get_input_socket(reader, writer, prompt)

            try:
                cat_idx_str, val_str = selection_str.split(); cat_idx, val = int(cat_idx_str), int(val_str)
                cat_name = self.categories[cat_idx - 1]; clue = self.board.get(cat_name, {}).get(val)
                if not clue or clue['played']: await self.broadcast("Alex: Let's pick one from the board, please."); continue
            except (ValueError, IndexError): await self.broadcast("Alex: Remember to specify category then value, like '1 200'."); continue
            
            clue['played'] = True
            await self.broadcast(f"Alex: The clue is...\n'{clue['q']}'", inverse=True)
            
            responded_players = set()
            while len(responded_players) < len(self.active_players):
                tasks = {pid: asyncio.create_task(p_reader.read(1024)) for pid, p_reader in self.player_readers.items() if pid in self.active_players and pid not in responded_players and p_reader}
                if self.is_single_player:
                    for pid in self.active_players:
                        if pid.startswith("Bot_") and pid not in responded_players and random.random() < 0.6:
                            tasks[pid] = asyncio.create_task(asyncio.sleep(random.uniform(0.5, 2.5)))
                if not tasks: break
                done, pending = await asyncio.wait(tasks.values(), timeout=8.0, return_when=asyncio.FIRST_COMPLETED)
                for task in pending: task.cancel()
                buzzed_in_pid = next((pid for pid, task in tasks.items() if task in done), None)
                
                if not buzzed_in_pid: await self.broadcast(f"Alex: And... time's up. The correct response was: {clue['a']}"); break
                responded_players.add(buzzed_in_pid)
                
                answer_str = ""
                if self.is_single_player and buzzed_in_pid.startswith("Bot_"):
                    answer_str = clue['a']; await self.broadcast(f"Bot {buzzed_in_pid[:6]} buzzes in!")
                else:
                    await self.broadcast(f"Player {self.player_map[buzzed_in_pid]} buzzes in!")
                    b_writer, b_reader = self.players[buzzed_in_pid], self.player_readers[buzzed_in_pid]
                    prompt = self._format_prompt("Your answer: "); answer_str = await utils.get_input_socket(b_reader, b_writer, prompt)
                
                is_correct = answer_str.lower() == clue['a'].lower() and ("what is" in answer_str.lower() or "who is" in answer_str.lower())
                
                if is_correct:
                    await self.broadcast("Alex: Correct!")
                    self.player_scores[buzzed_in_pid] += val; self.player_in_control = buzzed_in_pid; break
                else:
                    await self.broadcast(f"Alex: Oh, sorry, that is incorrect.")
                    self.player_scores[buzzed_in_pid] -= val
                    if len(responded_players) == len(self.active_players): await self.broadcast(f"Alex: The correct response was: {clue['a']}")

        await self.broadcast("\n--- FINAL JEOPARDY ---", inverse=True)
        final_cat = random.choice([c for c in self.all_clues.keys() if self.all_clues[c]])
        final_clue = random.choice(self.all_clues[final_cat])
        await self.broadcast(f"Alex: The final category is: {final_cat}")

        for pid in self.active_players:
            if self.player_scores.get(pid, 0) <= 0: self.final_jeopardy_bets[pid] = 0; continue
            if self.is_single_player and pid.startswith("Bot_"): self.final_jeopardy_bets[pid] = random.randint(0, self.player_scores[pid])
            else:
                writer, reader = self.players[pid], self.player_readers[pid]
                prompt = self._format_prompt(f"Player {self.player_map[pid]}, enter your bet: "); bet_str = await utils.get_input_socket(reader, writer, prompt)
                try: self.final_jeopardy_bets[pid] = min(max(0, int(bet_str)), self.player_scores[pid])
                except ValueError: self.final_jeopardy_bets[pid] = 0
        
        await self.broadcast(f"Alex: Here is the clue...\n'{final_clue['q']}'", inverse=True)
        for pid in self.active_players:
            if self.is_single_player and pid.startswith("Bot_"): self.final_jeopardy_answers[pid] = final_clue['a'] if random.random() < 0.6 else "I don't know"
            else:
                writer, reader = self.players[pid], self.player_readers[pid]
                prompt = self._format_prompt(f"Player {self.player_map[pid]}, your final answer: "); self.final_jeopardy_answers[pid] = await utils.get_input_socket(reader, writer, prompt)
        
        await self.broadcast("\n--- FINAL RESULTS ---", inverse=True); await self.broadcast(f"Alex: The correct response was... {final_clue['a']}")
        for pid in self.active_players:
            answer = self.final_jeopardy_answers.get(pid, ""); bet = self.final_jeopardy_bets.get(pid, 0)
            is_correct = answer.lower() == final_clue['a'].lower() and ("what is" in answer.lower() or "who is" in answer.lower())
            score_change = bet if is_correct else -bet; self.player_scores[pid] += score_change
            result = "was correct" if is_correct else "was incorrect"
            await self.broadcast(f"Alex: Player {self.player_map[pid]} {result} and wagered ${bet}. Final score: ${self.player_scores[pid]}")

        self.game_over = True
        winner_id = max(self.player_scores, key=self.player_scores.get)
        if not self.is_single_player and self.alliances.get(winner_id):
            ally_names = [f"Player {self.player_map[pid]}" for pid in self.alliances[winner_id] | {winner_id}]
            self.game_over_message = f"The winners are the {', '.join(ally_names)} alliance!"
        else: self.game_over_message = f"The winner is Player {self.player_map[winner_id]} with a score of ${self.player_scores[winner_id]}!"
        
        await self.broadcast("Alex: A fine game from all our contestants. We'll see you next time on Jeopardy!")
        await jeopardy_intermission.run_intermission(self)