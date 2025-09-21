# --- File: doors/the_price_is_right_mod.py ---
import asyncio
import random
import textwrap
import os
from utils import atascii_mod as utils
import the_price_is_right_intermission
from default_price_is_right_items import DEFAULT_ITEMS

ITEM_FILE = "price_is_right_items.txt"

class GameState:
    """Manages The Price Is Right game."""
    def __init__(self, players, player_readers):
        self.players = players
        self.player_readers = player_readers
        self.active_players = list(players.keys())
        self.player_map = {pid: i+1 for i, pid in enumerate(self.active_players)}
        self.game_over = False; self.game_over_message = ""

        if len(self.active_players) < 4:
            self.game_over = True
            self.game_over_message = "The Price Is Right requires at least 4 players to start."
        
        self.is_single_player = len(self.active_players) == 1
        if self.is_single_player and not self.game_over:
            for i in range(3):
                bot_id = f"Bot_{i+1}"
                self.players[bot_id] = None; self.player_readers[bot_id] = None
                self.active_players.append(bot_id)
                self.player_map[bot_id] = len(self.active_players)

        self.all_items = []
        self._load_items_from_file()

        self.player_winnings = {pid: 0 for pid in self.active_players}
        self.total_rounds = 4
        self.current_round = 1

        if not self.game_over and len(self.all_items) < self.total_rounds * 4: # 1 for main, 3 for pricing game
             self.game_over = True
             self.game_over_message = "Not enough items in the dictionary to play. Please add more items."

    # --- SETUP AND DATA METHODS ---
    def _load_items_from_file(self):
        for item_line in DEFAULT_ITEMS:
            try:
                year, name, price = item_line.strip().split(':', 2)
                self.all_items.append({'year': int(year), 'name': name, 'price': int(price)})
            except ValueError: continue
        
        if not os.path.exists(ITEM_FILE): return
        try:
            with open(ITEM_FILE, 'r') as f:
                for line in f:
                    if line.count(':') == 2:
                        year, name, price = line.strip().split(':', 2)
                        self.all_items.append({'year': int(year), 'name': name, 'price': int(price)})
        except Exception as e:
            print(f"Error loading item file: {e}")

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
    async def broadcast(self, message, inverse=False, delay=0.5, players_to_send=None):
        if delay > 0: await asyncio.sleep(delay)
        pids = players_to_send if players_to_send is not None else self.active_players
        display_tasks = []
        for pid in pids:
            writer, reader = self.players.get(pid), self.player_readers.get(pid)
            if writer and not writer.is_closing() and reader:
                task = asyncio.create_task(self._display_text(writer, reader, message, inverse))
                display_tasks.append(task)
        if display_tasks: await asyncio.gather(display_tasks)

    # --- GAME LOGIC ---
    def is_game_over(self): return self.game_over
    
    def _get_yodeler_display(self, steps):
        mountain = list("_________________________")
        position = min(steps, 25)
        if position < 25:
            mountain[position] = '^'
        yodeler_str = "".join(mountain)
        if position >= 25:
            yodeler_str += " <--- AAAAAHHHH!"
        return yodeler_str

    async def run_game(self):
        if self.is_game_over(): await self.broadcast(self.game_over_message, inverse=True); return
        await self.broadcast("Here it comes! From the Bob Barker Studio at Television City in Hollywood, it's The Price Is Right!", inverse=True)

        contestants_pool = list(self.active_players)

        while self.current_round <= self.total_rounds and len(contestants_pool) >= 4:
            await self.broadcast(f"\n--- ROUND {self.current_round} of {self.total_rounds}: CONTESTANTS' ROW ---", inverse=True)
            
            current_contestants = random.sample(contestants_pool, 4)
            contestant_names = ", ".join([f"Player {self.player_map[pid]}" for pid in current_contestants])
            await self.broadcast(f"Bob Barker: {contestant_names}, COME ON DOWN! You're the next four contestants!", delay=2)
            
            item = self.all_items.pop(random.randrange(len(self.all_items)))
            await self.broadcast(f"Bob Barker: And here's the first item up for bids!\nA brand new (in {item['year']}) {item['name']}!", delay=2)

            bids = {}
            for pid in current_contestants:
                bid_val = 0
                if self.is_single_player and pid.startswith("Bot_"):
                    variance = item['price'] * 0.2
                    bid_val = int(random.uniform(item['price'] - variance, item['price'] + variance))
                    await self.broadcast(f"Bot {pid[:6]} bids ${bid_val}.")
                else:
                    writer, reader = self.players[pid], self.player_readers[pid]
                    prompt = self._format_prompt(f"Player {self.player_map[pid]}, your bid: $")
                    bid_str = await utils.prompt_for_input(reader, writer, prompt)
                    try: bid_val = int(bid_str)
                    except (ValueError, TypeError): bid_val = 0
                bids[pid] = bid_val

            await self.broadcast(f"Bob Barker: The actual retail price is... ${item['price']}!", inverse=True, delay=2)
            
            winner_pid, winning_bid = None, -1
            for pid, bid in bids.items():
                if winning_bid < bid <= item['price']:
                    winner_pid, winning_bid = pid, bid

            if not winner_pid:
                await self.broadcast("Bob Barker: Everybody went over! A new item and new bids, please."); continue
            
            self.player_winnings[winner_pid] += item['price']
            await self.broadcast(f"Bob Barker: Player {self.player_map[winner_pid]} is the winner! Come on up here and play a pricing game!")
            contestants_pool.remove(winner_pid)

            await self.broadcast(f"\n--- PRICING GAME: CLIFF HANGERS ---", inverse=True, delay=2)
            await self.broadcast("Bob Barker: You'll guess the price of three small items. For every dollar you're off, our little yodeler will climb the mountain. Don't let him go over the edge at 25 steps!")

            yodeler_steps, game_won, prizes_won = 0, True, 0
            for i in range(3):
                await self.broadcast(f"Yodeler progress:\n{self._get_yodeler_display(yodeler_steps)}")
                prize = self.all_items.pop(random.randrange(len(self.all_items)))
                await self.broadcast(f"Bob Barker: Prize #{i+1}, a {prize['year']} {prize['name']}.")
                
                guess_val = 0
                if self.is_single_player and winner_pid.startswith("Bot_"):
                    variance = prize['price'] * 0.3; guess_val = int(random.uniform(prize['price'] - variance, prize['price'] + variance))
                    await self.broadcast(f"Bot {winner_pid[:6]} guesses ${guess_val}.")
                else:
                    writer, reader = self.players[winner_pid], self.player_readers[winner_pid]
                    prompt = self._format_prompt(f"Player {self.player_map[winner_pid]}, what is the price?: $")
                    guess_str = await utils.prompt_for_input(reader, writer, prompt)
                    try: guess_val = int(guess_str)
                    except (ValueError, TypeError): guess_val = 0
                
                diff = abs(prize['price'] - guess_val)
                yodeler_steps += diff
                await self.broadcast(f"Bob Barker: The actual price was ${prize['price']}. You were off by ${diff}. The yodeler moves {diff} steps.", delay=2)

                if yodeler_steps >= 25:
                    await self.broadcast(f"Yodeler progress:\n{self._get_yodeler_display(yodeler_steps)}", delay=1.5)
                    await self.broadcast("Bob Barker: Oh no! The yodeler went right over the cliff! So sorry.", inverse=True)
                    game_won = False; break
                else:
                    prizes_won += prize['price']
            
            if game_won:
                self.player_winnings[winner_pid] += prizes_won
                await self.broadcast("Bob Barker: Congratulations! You've won all three prizes and kept our yodeler safe!", inverse=True)

            self.current_round += 1

        self.game_over = True
        if self.player_winnings:
            winner_id = max(self.player_winnings, key=self.player_winnings.get)
            self.game_over_message = f"Our big winner today is Player {self.player_map[winner_id]} with ${self.player_winnings[winner_id]} in cash and prizes!"
        else:
            self.game_over_message = "No winners today, but thanks for playing!"
        
        await self.broadcast(self.game_over_message)
        await self.broadcast("\nBob Barker: This is Bob Barker reminding you, help control the pet population. Have your pets spayed or neutered. Goodbye, everybody!", inverse=True)
        
        await the_price_is_right_intermission.run_intermission(self)