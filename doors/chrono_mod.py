# --- File: doors/chrono_mod.py (Chrono-Traders: The Æon Flux) ---
import asyncio
import random
import textwrap
from utils import atascii_mod as utils

class GameState:
    """Manages the time-traveling market game."""
    def __init__(self, players, player_readers):
        self.players = players
        self.player_readers = player_readers
        self.active_players = list(players.keys())
        self.player_map = {pid: i+1 for i, pid in enumerate(self.active_players)}

        self.is_single_player = len(self.active_players) == 1
        if self.is_single_player:
            for i in range(3):
                bot_id = f"Bot_{i+1}"
                self.players[bot_id] = None; self.player_readers[bot_id] = None
                self.active_players.append(bot_id)
                self.player_map[bot_id] = len(self.active_players)
        
        self.wallets = {pid: 1000 for pid in self.active_players}
        self.inventories = {pid: {} for pid in self.active_players}
        self.cargo_limits = {pid: 20 for pid in self.active_players}
        self.ready_players = set()
        self.alliances = {pid: set() for pid in self.active_players}
        self.alliance_requests = {pid: set() for pid in self.active_players}
        self.time_zones = {
            "Ancient Rome": {'Marble': (10,50), 'Wine': (5,20), 'Scrolls': (20,80)},
            "Ming Dynasty": {'Silk': (50,200), 'Tea': (15,60), 'Porcelain': (40,150)},
            "Victorian London": {'Steel': (100,300), 'Coal': (20,70), 'Gears': (80,250)},
            "The Future": {'Data-Chips': (500,1500), 'Anti-Grav': (1000,3000), 'Bio-Gel': (250,800)}
        }
        self.current_zone = "Ancient Rome"; self.market_prices = {}; self._update_market()
        self.rounds_left = 10; self.game_over_message = ""
        
    def _update_market(self):
        self.market_prices = {}
        for item, price_range in self.time_zones[self.current_zone].items():
            self.market_prices[item] = random.randint(price_range[0], price_range[1])

    # --- NEW FORMATTING AND PAGINATION HELPERS ---
    def _format_and_paginate(self, text, line_width=35, page_height=22):
        if not isinstance(text, str): text = str(text)
        all_formatted_lines = []
        original_lines = text.split('\r')
        for line in original_lines:
            wrapped_sub_lines = textwrap.wrap(line, width=line_width, replace_whitespace=False, drop_whitespace=False)
            if not wrapped_sub_lines: wrapped_sub_lines.append('')
            for sub_line in wrapped_sub_lines:
                if len(sub_line) < 30: all_formatted_lines.append(sub_line + chr(155))
                else: all_formatted_lines.append(f" {sub_line.ljust(line_width)} ")
        pages = ["\r".join(all_formatted_lines[i:i + page_height]) for i in range(0, len(all_formatted_lines), page_height)]
        return pages if pages else ['']
    async def _wait_for_key(self, writer, reader, page_num, total_pages):
        prompt_text = f" --- Press Enter for More ({page_num}/{total_pages}) --- "
        await utils.get_input_socket(reader, writer, prompt_text)
    async def _display_text(self, writer, reader, text, inverse=False):
        if writer.is_closing(): return
        pages = self._format_and_paginate(text)
        for i, page in enumerate(pages):
            utils.write_line_socket(writer, page, inverse)
            if i < len(pages) - 1:
                await self._wait_for_key(writer, reader, i + 1, len(pages))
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

    def get_initial_status(self):
        return "The Chrono-Flux stabilizes. You find yourself in a temporal nexus. The goal: profit."

    def is_game_over(self):
        if self.rounds_left <= 0:
            active_wallets = {pid: self.wallets[pid] for pid in self.active_players if pid in self.wallets}
            if not active_wallets:
                self.game_over_message = "The final jump fades. No traders remain to claim victory."; return True
            if self.active_players and len(self.active_players) > 1:
                first = self.active_players[0]; alliance_block = self.alliances.get(first, set()) | {first}
                if all(p_id in alliance_block for p_id in self.active_players):
                    winner_names = ", ".join([f"Trader {self.player_map[pid]}" for pid in self.active_players])
                    total_wealth = sum(active_wallets.values())
                    self.game_over_message = f"The {winner_names} cartel dominates the timeline with a combined wealth of {total_wealth} Chrono-Crystals!"; return True
            winner_id = max(active_wallets, key=active_wallets.get); winner_name = f"Trader {self.player_map[winner_id]}"
            self.game_over_message = f"The final time jump fades. The most successful merchant is {winner_name} with {self.wallets[winner_id]} Chrono-Crystals!"; return True
        return False
        
    def get_status_for_player(self, player_id):
        cargo_current = sum(self.inventories[player_id].values()); cargo_limit = self.cargo_limits[player_id]
        status = f"\r--- TRADER {self.player_map[player_id]} --- ERA: {self.current_zone} ({self.rounds_left} jumps left)\r"
        status += f"WALLET: {self.wallets[player_id]} Chrono-Crystals\r"
        status += "MARKET PRICES: " + ", ".join([f"{item}:{price}" for item, price in self.market_prices.items()]) + "\r"
        cargo_str = ", ".join([f"{item} x{qty}" for item, qty in self.inventories[player_id].items()]) or "Empty"
        status += f"CARGO ({cargo_current}/{cargo_limit}): {cargo_str}\r"
        ally_nums = [str(self.player_map[ally_id]) for ally_id in self.alliances[player_id]]
        if ally_nums: status += f"CARTEL ALLIES: Trader {', '.join(ally_nums)}\r"
        status += "CMD: buy <qty> <item>, sell <qty> <item>, ready, ally <num>, betray <num>"
        return status
        
    def _get_bot_action(self, bot_id):
        if self.inventories[bot_id]:
            best_to_sell, max_price = None, -1
            for item, qty in self.inventories[bot_id].items():
                if self.market_prices.get(item, 0) > max_price: max_price = self.market_prices[item]; best_to_sell = item
            if best_to_sell and max_price > 100: return f"sell {self.inventories[bot_id][best_to_sell]} {best_to_sell}"
        cargo_space = self.cargo_limits[bot_id] - sum(self.inventories[bot_id].values())
        if cargo_space > 0:
            best_to_buy = min(self.market_prices, key=self.market_prices.get); price = self.market_prices[best_to_buy]
            can_afford = self.wallets[bot_id] // price if price > 0 else 999
            qty_to_buy = min(cargo_space, can_afford, 5)
            if qty_to_buy > 0: return f"buy {qty_to_buy} {best_to_buy}"
        return "ready"

    def process_command(self, player_id, command_str):
        parts = command_str.lower().split(); verb, args = (parts[0], parts[1:]) if parts else ('', [])
        if verb in ['ally', 'betray']:
            if self.is_single_player: return ["Alliances are not available in single-player mode."]
            if not args: return [f"Who do you want to {verb}? (e.g., {verb} 2)"]
            try: target_num = int(args[0]); target_id = next((pid for pid, num in self.player_map.items() if num == target_num), None)
            except (ValueError, IndexError): return ["Invalid trader number."]
            if not target_id or target_id not in self.active_players: return ["Invalid trader number."]
            if target_id == player_id: return [f"You can't {verb} yourself."]
            if verb == 'ally':
                if target_id in self.alliances[player_id]: return ["You are already in a cartel with them."]
                if player_id in self.alliance_requests[target_id]:
                    self.alliances[player_id].add(target_id); self.alliances[target_id].add(player_id)
                    self.alliance_requests[target_id].remove(player_id)
                    return [f"A trade cartel is formed between Trader {self.player_map[player_id]} and Trader {self.player_map[target_id]}!"]
                else: self.alliance_requests[player_id].add(target_id); return [f"Trader {self.player_map[player_id]} sends a cartel proposal to Trader {self.player_map[target_id]}."]
            if verb == 'betray':
                if target_id not in self.alliances[player_id]: return ["You aren't in a cartel with them."]
                self.alliances[player_id].remove(target_id); self.alliances[target_id].remove(player_id)
                return [f"The cartel is broken! Trader {self.player_map[player_id]} has betrayed Trader {self.player_map[target_id]}!"]
        if verb == "buy" and len(args) >= 2:
            try:
                qty = int(args[0]); item_name = " ".join(args[1:]); item = next((k for k in self.market_prices.keys() if k.lower() == item_name), None)
                if not item or qty <= 0: return ["Invalid item or quantity."]
                if sum(self.inventories[player_id].values()) + qty > self.cargo_limits[player_id]: return ["Not enough cargo space!"]
                cost = self.market_prices[item] * qty
                if self.wallets[player_id] < cost: return ["Not enough Chrono-Crystals."]
                self.wallets[player_id] -= cost; self.inventories[player_id][item] = self.inventories[player_id].get(item, 0) + qty
                return [f"Purchased {qty} {item} for {cost} Chrono-Crystals."]
            except ValueError: return ["Invalid quantity."]
        elif verb == "sell" and len(args) >= 2:
            try:
                qty = int(args[0]); item_name = " ".join(args[1:]); item = next((k for k in self.inventories[player_id].keys() if k.lower() == item_name), None)
                if not item or qty <= 0 or self.inventories[player_id].get(item, 0) < qty: return ["You don't have that many to sell."]
                if item not in self.market_prices: return [f"{item} cannot be sold in this time zone."]
                earnings = self.market_prices[item] * qty; self.wallets[player_id] += earnings; self.inventories[player_id][item] -= qty
                if self.inventories[player_id][item] == 0: del self.inventories[player_id][item]
                return [f"Sold {qty} {item} for {earnings} Chrono-Crystals."]
            except ValueError: return ["Invalid quantity."]
        elif verb == "ready":
            if player_id in self.ready_players: return ["You are already ready to time jump."]
            self.ready_players.add(player_id)
            num_human_ready = len([p for p in self.ready_players if not p.startswith('Bot_')])
            num_human_total = len([p for p in self.active_players if not p.startswith('Bot_')])
            return [f"Trader {self.player_map[player_id]} is ready to jump. ({num_human_ready}/{num_human_total})"]
        return ["Invalid command."]

    async def check_for_paradox_event(self):
        if random.random() < 0.25:
            await self.broadcast("PARADOX ALERT! A temporal anomaly has been detected!", inverse=True)
            item_to_spike = random.choice(list(self.market_prices.keys())); spike_multiplier = random.randint(3, 5)
            self.market_prices[item_to_spike] *= spike_multiplier
            await self.broadcast(f"A ripple in the timeline has made {item_to_spike} incredibly valuable in this era! Price spiked to {self.market_prices[item_to_spike]}!", inverse=True)

    async def get_player_round_commands(self, player_id):
        if self.is_single_player and player_id.startswith("Bot_"):
            await asyncio.sleep(1.0)
            action = self._get_bot_action(player_id); self.process_command(player_id, action)
            self.process_command(player_id, "ready"); return
        writer, reader = self.players[player_id], self.player_readers[player_id]
        while player_id not in self.ready_players:
            if writer.is_closing():
                self.ready_players.add(player_id) 
                if player_id in self.active_players: self.active_players.remove(player_id)
                if player_id in self.wallets: del self.wallets[player_id]
                await self.broadcast(f"Trader {self.player_map[player_id]} has been lost to the time stream!", inverse=True); break
            await self._display_text(writer, reader, self.get_status_for_player(player_id))
            prompt = self._format_prompt(f"Trade order for Trader {self.player_map[player_id]} > ")
            command_str = await utils.get_input_socket(reader, writer, prompt)
            result_messages = self.process_command(player_id, command_str)
            if "ready to jump" in "\r".join(result_messages): await self.broadcast("\r".join(result_messages))
            else: await self._display_text(writer, reader, "\r".join(result_messages))

    async def run_game(self):
        await self.broadcast(self.get_initial_status())
        while not self.is_game_over():
            player_tasks = {pid: asyncio.create_task(self.get_player_round_commands(pid)) for pid in self.active_players}
            if not player_tasks: break
            await asyncio.gather(*player_tasks.values())
            if not all(p in self.ready_players for p in self.active_players): break
            self.rounds_left -= 1
            if self.is_game_over(): break
            self.ready_players.clear(); self.current_zone = random.choice(list(self.time_zones.keys())); self._update_market()
            await self.broadcast(f"The temporal flux shifts! Everyone is pulled into {self.current_zone}!", inverse=True, delay=2)
            await self.check_for_paradox_event()