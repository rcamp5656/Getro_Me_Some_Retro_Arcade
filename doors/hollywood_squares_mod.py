# --- File: doors/hollywood_squares_mod.py ---
import asyncio
import random
import textwrap
import os
from utils import atascii_mod as utils
import hollywood_squares_intermission
from default_hollywood_squares_qs import DEFAULT_QUESTIONS

QUESTION_FILE = "hollywood_squares_qs.txt"

class GameState:
    """Manages the Hollywood Squares game."""
    def __init__(self, players, player_readers):
        self.players, self.player_readers = players, player_readers
        self.active_players = list(players.keys())
        self.player_map = {pid: i+1 for i, pid in enumerate(self.active_players)}
        self.game_over = False; self.game_over_message = ""

        if len(self.active_players) < 2:
            self.game_over = True
            self.game_over_message = "Hollywood Squares requires at least 2 players to start."
        
        self.is_single_player = len(self.active_players) == 1
        if self.is_single_player and not self.game_over:
            bot_id = "Bot_1"
            self.players[bot_id] = None; self.player_readers[bot_id] = None
            self.active_players.append(bot_id)
            self.player_map[bot_id] = 2

        # Assign players to X and O
        self.player_x = self.active_players[0]
        self.player_o = self.active_players[1]
        self.current_turn = 'X' # X always goes first
        
        self.all_questions = list(DEFAULT_QUESTIONS)
        self._load_questions_from_file()

        self.board = [[' ' for _ in range(3)] for _ in range(3)]
        self.celebrities = [
            ["Knight Lightning", "Acid Burn", "The Woz"],
            ["Captain Crunch", "The Phantom Phreak", "Gandalf"],
            ["Crash Override", "Cereal Killer", "Lord Nikon"]
        ]
        random.shuffle(self.celebrities[0]); random.shuffle(self.celebrities[1]); random.shuffle(self.celebrities[2])

        if not self.game_over and len(self.all_questions) < 9:
            self.game_over = True
            self.game_over_message = "There aren't enough questions in the dictionary to fill the board!"

    def _load_questions_from_file(self):
        if not os.path.exists(QUESTION_FILE): return
        try:
            with open(QUESTION_FILE, 'r') as f:
                for line in f:
                    if line.count('::') == 2:
                        q, correct_a, bluff_a = line.strip().split('::', 2)
                        self.all_questions.append({'question': q, 'correct_answer': correct_a, 'bluff_answer': bluff_a})
        except Exception as e:
            print(f"Error loading question file: {e}")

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
        s = "---------------------\n"
        for r in range(3):
            s += f"| {self.board[r][0]} | {self.board[r][1]} | {self.board[r][2]} |\n"
            s += "---------------------\n"
        return s

    def get_status_for_player(self):
        status = "Welcome to Hollywood Squares!\n"
        status += self.get_board_display()
        status += f"Player X: {self.player_x[:6]}\n"
        status += f"Player O: {self.player_o[:6]}\n\n"
        turn_player_id = self.player_x if self.current_turn == 'X' else self.player_o
        status += f"It's {self.current_turn}'s turn ({turn_player_id[:6]})."
        return status

    def _check_for_win(self):
        for i in range(3):
            if self.board[i][0] == self.board[i][1] == self.board[i][2] != ' ': return self.board[i][0]
            if self.board[0][i] == self.board[1][i] == self.board[2][i] != ' ': return self.board[0][i]
        if self.board[0][0] == self.board[1][1] == self.board[2][2] != ' ': return self.board[0][0]
        if self.board[0][2] == self.board[1][1] == self.board[2][0] != ' ': return self.board[0][2]
        if all(self.board[r][c] != ' ' for r in range(3) for c in range(3)): return "Draw"
        return None

    def _get_bot_choice(self):
        """Simple Bot AI for selecting a square."""
        # This AI is simple: it just picks a random empty square.
        empty_squares = []
        for r in range(3):
            for c in range(3):
                if self.board[r][c] == ' ':
                    empty_squares.append(r * 3 + c + 1)
        return random.choice(empty_squares)

    async def run_game(self):
        if self.is_game_over(): await self.broadcast(self.game_over_message, inverse=True); return
        await self.broadcast("Welcome to Hollywood Squares, where our stars are brighter... because they're pixels!", inverse=True)

        questions = random.sample(self.all_questions, 9)

        while not self.is_game_over():
            turn_player_id = self.player_x if self.current_turn == 'X' else self.player_o
            writer, reader = self.players.get(turn_player_id), self.player_readers.get(turn_player_id)
            
            await self.broadcast(self.get_status_for_player())

            square = -1
            while square == -1:
                if self.is_single_player and turn_player_id.startswith("Bot_"):
                    await asyncio.sleep(1.5); choice = self._get_bot_choice()
                    await self.broadcast(f"The Bot chooses square {choice}.")
                else:
                    prompt = self._format_prompt("Choose a square (1-9): ")
                    choice_str = await utils.prompt_for_input(reader, writer, prompt)
                    try: choice = int(choice_str)
                    except (ValueError, TypeError): continue
                
                if 1 <= choice <= 9:
                    r, c = (choice - 1) // 3, (choice - 1) % 3
                    if self.board[r][c] == ' ':
                        square = choice
            
            r, c = (square - 1) // 3, (square - 1) % 3
            celebrity = self.celebrities[r][c]
            question_data = questions.pop()

            await self.broadcast(f"For square #{square}, here is {celebrity}:", inverse=True)
            await self.broadcast(f"Question: {question_data['question']}")

            # Celebrity gives their answer (might be a bluff)
            is_bluffing = random.choice([True, False])
            celebrity_answer = question_data['bluff_answer'] if is_bluffing else question_data['correct_answer']
            await self.broadcast(f"{celebrity}'s Answer: {celebrity_answer}", delay=2)

            # Player agrees or disagrees
            player_judgment = ""
            if self.is_single_player and turn_player_id.startswith("Bot_"):
                await asyncio.sleep(1.5)
                # Bot has a 75% chance of being correct
                player_judgment = "agree" if not is_bluffing else "disagree"
                if random.random() > 0.75: # Bot makes a mistake
                    player_judgment = "disagree" if not is_bluffing else "agree"
                await self.broadcast(f"The Bot decides to {player_judgment}.")
            else:
                prompt = self._format_prompt("Do you AGREE or DISAGREE? ")
                player_judgment = await utils.prompt_for_input(reader, writer, prompt)
            
            player_judgment = player_judgment.lower()
            player_correct = (player_judgment == "agree" and not is_bluffing) or \
                             (player_judgment == "disagree" and is_bluffing)
            
            await self.broadcast(f"The correct answer was: {question_data['correct_answer']}", inverse=True)
            if player_correct:
                await self.broadcast(f"You were right! You get the square!")
                self.board[r][c] = self.current_turn
            else:
                await self.broadcast(f"Oh, sorry, that's wrong! You lose the square.")
            
            winner = self._check_for_win()
            if winner:
                self.game_over = True
                if winner == "Draw": self.game_over_message = "It's a draw! A true battle of wits."
                else:
                    winner_pid = self.player_x if winner == 'X' else self.player_o
                    self.game_over_message = f"That's three in a row! Player {winner} ({winner_pid[:6]}) wins the game!"
                await self.broadcast(self.get_board_display()) # Show final board
            else:
                self.current_turn = 'O' if self.current_turn == 'X' else 'X'

        await self.broadcast(self.game_over_message, inverse=True, delay=2)
        await hollywood_squares_intermission.run_intermission(self)