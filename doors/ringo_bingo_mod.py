# --- File: doors/ringo_bingo_mod.py ---
import asyncio
import random
import textwrap
from . import general_translator_mod as utils

class GameState:
    """Manages the Ringo Bingo game."""
    def __init__(self, players, player_readers):
        self.players, self.player_readers = players, player_readers
        self.active_players = list(players.keys())
        self.player_map = {pid: i+1 for i, pid in enumerate(self.active_players)}
        self.game_over = False; self.game_over_message = ""

        # --- MULTIPLAYER ONLY CHECK ---
        if len(self.active_players) < 2:
            self.game_over = True
            self.game_over_message = "Ringo Bingo requires at least 2 players to start."
            # No single-player mode for this game.
            self.is_single_player = False
        
        self.player_cards = {pid: [] for pid in self.active_players}
        self.called_numbers = set()
        self.last_five_called = []
        self.winner = None

    # --- SETUP AND CARD GENERATION ---
    def _generate_card(self):
        """Generates a standard 5x5 bingo card."""
        card = [[0 for _ in range(5)] for _ in range(5)]
        ranges = [(1, 15), (16, 30), (31, 45), (46, 60), (61, 75)]
        for col in range(5):
            numbers = random.sample(range(ranges[col][0], ranges[col][1] + 1), 5)
            for row in range(5):
                card[row][col] = numbers[row]
        
        # Set the free space
        card[2][2] = "FS" # Free Space
        return card

    async def _prompt_for_card_count(self):
        """Asks each player how many cards they want."""
        for pid in self.active_players:
            writer, reader = self.players.get(pid), self.player_readers.get(pid)
            if writer and not writer.is_closing():
                count = 0
                while count not in [1, 2, 3]:
                    prompt = self._format_prompt(f"Player {self.player_map[pid]}, how many cards (1-3)? ")
                    try:
                        choice_str = await utils.prompt_for_input(reader, writer, prompt)
                        choice = int(choice_str)
                        if 1 <= choice <= 3:
                            count = choice
                        else:
                            await self._display_text(writer, reader, "Please enter a number between 1 and 3.")
                    except (ValueError, TypeError):
                        await self._display_text(writer, reader, "Invalid input. Please enter 1, 2, or 3.")
                
                for _ in range(count):
                    self.player_cards[pid].append(self._generate_card())

    # --- FORMATTING AND PAGINATION HELPERS ---
    def _format_and_paginate(self, text, line_width=35, page_height=22):
        if not isinstance(text, str): text = str(text)
        all_formatted_lines = []; original_lines = text.split('\n')
        for line in original_lines:
            # Special case for card display, don't wrap it
            if line.startswith(" ********** BINGO **********"):
                all_formatted_lines.append(line); continue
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

    def get_card_display(self, card):
        """Returns a string representation of a single bingo card."""
        s = " ********** BINGO **********\n"
        s += " * B  * I  * N  * G  * O  *\n"
        s += " ***************************\n"
        for r in range(5):
            row_str = " *"
            for c in range(5):
                val = card[r][c]
                if val == "FS" or val in self.called_numbers:
                    # Marked number
                    cell = f"({str(val).center(2)})"
                else:
                    # Unmarked number
                    cell = f" {str(val).center(2)} "
                row_str += cell + "*"
            s += row_str + "\n"
        s += " ***************************"
        return s

    def get_status_for_player(self, player_id):
        status = "Your Bingo Cards:\n"
        cards = self.player_cards.get(player_id, [])
        for i, card in enumerate(cards):
            status += f"\n--- Card {i+1} of {len(cards)} ---\n"
            status += self.get_card_display(card) + "\n"
        
        last_called_str = ", ".join(map(str, self.last_five_called))
        status += f"\nLast 5 Numbers Called: {last_called_str}\n"
        status += "Type 'BINGO!' if you have a win!"
        return status

    def _check_for_bingo(self, card):
        """Checks a card for any winning lines."""
        lines = []
        # Rows and Columns
        for i in range(5):
            lines.append([card[i][j] for j in range(5)]) # Row i
            lines.append([card[j][i] for j in range(5)]) # Column i
        # Diagonals
        lines.append([card[i][i] for i in range(5)])
        lines.append([card[i][4-i] for i in range(5)])

        for line in lines:
            if all(val == "FS" or val in self.called_numbers for val in line):
                return True
        return False

    async def run_game(self):
        if self.is_game_over(): await self.broadcast(self.game_over_message, inverse=True); return
        
        await self.broadcast("Welcome to Ringo Bingo! Let's get this game started!", inverse=True)
        await self._prompt_for_card_count()

        await self.broadcast("All cards are set! The first number will be called shortly. Good luck!", delay=2)

        while not self.is_game_over() and self.active_players:
            # Display status to all players
            display_tasks = []
            for pid in self.active_players:
                writer, reader = self.players.get(pid), self.player_readers.get(pid)
                if writer and not writer.is_closing():
                    task = asyncio.create_task(self._display_text(writer, reader, self.get_status_for_player(pid)))
                    display_tasks.append(task)
            if display_tasks: await asyncio.gather(display_tasks)

            # Call a new number
            available_numbers = [n for n in range(1, 76) if n not in self.called_numbers]
            if not available_numbers:
                self.game_over = True; self.game_over_message = "All numbers have been called! It's a draw!"; break
            
            new_number = random.choice(available_numbers)
            self.called_numbers.add(new_number)
            self.last_five_called.insert(0, new_number)
            if len(self.last_five_called) > 5: self.last_five_called.pop()
            
            letter = "BINGO"[(new_number - 1) // 15]
            await self.broadcast(f"\nRINGO SAYS: The next number is... {letter}-{new_number}!", inverse=True, delay=2)

            # Listen for "BINGO!" calls for a few seconds
            tasks = {pid: asyncio.create_task(p_reader.read(1024)) for pid, p_reader in self.player_readers.items() if pid in self.active_players and p_reader}
            if not tasks: break
            
            done, pending = await asyncio.wait(tasks.values(), timeout=5.0, return_when=asyncio.FIRST_COMPLETED)
            for task in pending: task.cancel()

            caller_pid = None
            for pid, task in tasks.items():
                if task in done:
                    try:
                        data = task.result().decode().strip().upper()
                        if "BINGO" in data:
                            caller_pid = pid; break
                    except (UnicodeDecodeError, AttributeError):
                        continue
            
            if caller_pid:
                await self.broadcast(f"Player {self.player_map[caller_pid]} has called BINGO! Checking their cards...", inverse=True)
                await asyncio.sleep(2)

                has_win = False
                winning_card_display = ""
                for card in self.player_cards.get(caller_pid, []):
                    if self._check_for_bingo(card):
                        has_win = True
                        winning_card_display = self.get_card_display(card)
                        break
                
                if has_win:
                    self.game_over = True
                    self.winner = caller_pid
                    self.game_over_message = f"It's a valid BINGO! Player {self.player_map[self.winner]} wins the game!\n\nWinning Card:\n{winning_card_display}"
                else:
                    await self.broadcast(f"False alarm! Player {self.player_map[caller_pid]} does not have a bingo. The game continues...")
                    await asyncio.sleep(2)