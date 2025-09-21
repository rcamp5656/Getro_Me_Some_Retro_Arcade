# --- File: doors/worldwar_mod.py (Beat Street: Turf War) ---
import asyncio
import random
import math
import textwrap
from utils import atascii_mod as utils

class Unit:
    """Represents a crew member with stats, progression, and abilities."""
    def __init__(self, owner_id, crew_num, unit_type, unit_id):
        self.owner_id, self.crew_num, self.unit_type, self.unit_id = owner_id, crew_num, unit_type, unit_id
        self.x, self.y = -1, -1; self.moves_left = 1; self.vibes = 0; self.rank = "Rookie"
        self.health, self.max_health = self._get_base_stats()
        self.special_cooldown = 0; self.is_invisible = False
    def _get_base_stats(self):
        stats = {'tagger': (10, 10), 'b-boy': (20, 20), 'lookout': (8, 8), 'train_car': (1, 1), 'legend': (40, 40)}
        return stats.get(self.unit_type, (1, 1))
    def set_position(self, x, y): self.x, self.y = x, y
    def gain_vibes(self, amount):
        if self.rank == "King" or self.rank == "Legend": return False, ""
        self.vibes += amount; promo_msg = ""
        if self.rank == "Rookie" and self.vibes >= 10:
            self.rank = "Veteran"; self.max_health += 5; self.health = self.max_health
            promo_msg = f"{self!r} has earned enough respect to become a Veteran!"
        elif self.rank == "Veteran" and self.vibes >= 30:
            self.rank = "King" if self.unit_type == 'tagger' else "Legend"
            self.max_health += 10; self.health = self.max_health
            promo_msg = f"Word on the street is {self!r} is now a {self.rank}!"
        return True, promo_msg
    def __repr__(self):
        rank_char = f"({self.rank[0]})" if self.rank != "Rookie" else ""
        if self.owner_id == "neutral":
            if self.unit_type == "train_car": return "TRAIN"
            if self.unit_type == "legend": return "TURBO"
        return f"{self.crew_num}{self.unit_type[0].upper()}{self.unit_id[-1]}{rank_char}"

class Tile:
    def __init__(self, x, y, terrain='street'):
        self.x, self.y, self.terrain = x, y, terrain
        self.owner_id, self.crew_num, self.unit = None, None, None
    def get_display(self, player_id):
        if self.unit:
            if self.unit.is_invisible and self.unit.owner_id != player_id:
                 return f"({self.crew_num or ' '})"
            return f"[{self.unit!r}]"
        if self.crew_num and self.terrain != 'hideout': return f"({self.crew_num})"
        if self.terrain == 'hideout': return f"<{self.crew_num}H>"
        if self.terrain == 'subway': return "=#="
        return " . "

class TurnManager:
    def __init__(self, player_ids, game_state, max_turns=60):
        self.player_ids, self.game_state = list(player_ids), game_state
        self.current_turn_index, self.current_player_id = 0, self.player_ids[0] if self.player_ids else None
        self.turns_left = max_turns
    def next_turn(self):
        if not self.player_ids: return
        self.game_state.reduce_cooldowns(self.current_player_id)
        self.current_turn_index = (self.current_turn_index + 1) % len(self.player_ids)
        self.current_player_id = self.player_ids[self.current_turn_index]
        if self.current_turn_index == 0: self.turns_left -= 1
    def remove_player(self, player_id):
        if player_id in self.player_ids:
            if self.player_ids.index(player_id) < self.current_turn_index: self.current_turn_index -= 1
            self.player_ids.remove(player_id)
            if not self.player_ids: self.current_player_id = None
            else:
                self.current_turn_index %= len(self.player_ids)
                self.current_player_id = self.player_ids[self.current_turn_index]

class GameState:
    def __init__(self, players, player_readers):
        self.players, self.player_readers = players, player_readers
        self.active_players = list(players.keys())
        self.player_map = {pid: i+1 for i, pid in enumerate(self.active_players)}
        
        self.is_single_player = len(self.active_players) == 1
        if self.is_single_player:
            for i in range(3):
                bot_id = f"Bot_{i+1}"
                self.players[bot_id] = None; self.player_readers[bot_id] = None
                self.active_players.append(bot_id)
                self.player_map[bot_id] = len(self.active_players)

        self.turn_manager = TurnManager(self.active_players, self)
        self.game_over_message = ""; self.unit_counter = 0; self.BOARD_SIZE = 12
        self.board = [[Tile(x, y) for y in range(self.BOARD_SIZE)] for x in range(self.BOARD_SIZE)]
        self.units = {pid: [] for pid in self.active_players}
        self.rep = {pid: 100 for pid in self.active_players}
        self.hideouts = {}
        self.alliances = {pid: set() for pid in self.active_players}
        self.alliance_requests = {pid: set() for pid in self.active_players}
        self.event_flags = {"train_spawned": False, "turbo_spawned": False, "crackdown_active": 0}
        self._setup_board()

    # --- NEW FORMATTING AND PAGINATION HELPERS ---
    def _format_and_paginate(self, text, line_width=35, page_height=22):
        if not isinstance(text, str): text = str(text)
        # Special case: do not format the map display
        if "    A   B   C " in text: return [text]
        all_formatted_lines = []
        original_lines = text.split('\n')
        for line in original_lines:
            wrapped_sub_lines = textwrap.wrap(line, width=line_width, replace_whitespace=False, drop_whitespace=False)
            if not wrapped_sub_lines: wrapped_sub_lines.append('')
            for sub_line in wrapped_sub_lines:
                if len(sub_line) < 30: all_formatted_lines.append(sub_line + chr(155))
                else: all_formatted_lines.append(f" {sub_line.ljust(line_width)} ")
        pages = ["\n".join(all_formatted_lines[i:i + page_height]) for i in range(0, len(all_formatted_lines), page_height)]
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

    def _get_new_unit_id(self): self.unit_counter += 1; return f"u{self.unit_counter}"
    def _setup_board(self):
        corners = [(1, 1), (self.BOARD_SIZE-2, 1), (1, self.BOARD_SIZE-2), (self.BOARD_SIZE-2, self.BOARD_SIZE-2)]
        for i, player_id in enumerate(self.active_players):
            hx, hy = corners[i]; self.hideouts[player_id] = (hx, hy)
            tile = self.board[hx][hy]; tile.terrain = 'hideout'; tile.owner_id = player_id; tile.crew_num = self.player_map[player_id]
            self.create_unit(player_id, 'tagger', hx + (1 if hx == 1 else -1), hy)
            self.create_unit(player_id, 'b-boy', hx, hy + (1 if hy == 1 else -1))
        for i in range(2, self.BOARD_SIZE - 2): self.board[self.BOARD_SIZE // 2][i].terrain = 'subway'
    def create_unit(self, owner_id, unit_type, x, y):
        crew_num = self.player_map.get(owner_id, 0); new_id = self._get_new_unit_id(); unit = Unit(owner_id, crew_num, unit_type, new_id)
        if 0 <= x < self.BOARD_SIZE and 0 <= y < self.BOARD_SIZE and self.board[x][y].unit is None:
            unit.set_position(x, y)
            if owner_id != "neutral" and owner_id in self.units: self.units[owner_id].append(unit)
            self.board[x][y].unit = unit; return unit
        return None
    async def broadcast(self, message, inverse=False, delay=0.5):
        if delay > 0: await asyncio.sleep(delay)
        display_tasks = []
        for pid in self.active_players:
            writer, reader = self.players.get(pid), self.player_readers.get(pid)
            if writer and not writer.is_closing() and reader:
                task = asyncio.create_task(self._display_text(writer, reader, message, inverse))
                display_tasks.append(task)
        if display_tasks: await asyncio.gather(display_tasks)
    def get_initial_status(self): return "A 4-way turf war ignites! Only one crew can be king. Let's get fresh!"
    def reduce_cooldowns(self, player_id):
        if player_id in self.units:
            for unit in self.units[player_id]:
                if unit.special_cooldown > 0: unit.special_cooldown -= 1
    async def check_for_events(self):
        if self.turn_manager.current_turn_index != 0: return
        turn = 60 - self.turn_manager.turns_left
        if self.event_flags["crackdown_active"] > 0: await self.handle_police_crackdown()
        if turn == 10 and not self.event_flags["train_spawned"]: await self.play_movie_midnight_train()
        if turn == 20 and not self.event_flags["turbo_spawned"]: await self.play_movie_turbo_challenge()
        if turn == 30 and self.event_flags["crackdown_active"] == 0: await self.play_movie_police_crackdown()
    async def play_movie_midnight_train(self):
        self.event_flags["train_spawned"] = True; await self.broadcast("[EVENT] The ALL-CITY EXPRESS rolls into view. First crew to tag it gets major props!", inverse=True)
        x, y = self.BOARD_SIZE // 2, self.BOARD_SIZE // 2
        if self.board[x][y].unit is not None: self.board[x][y].unit = None; self.create_unit("neutral", 'train_car', x, y)
    async def play_movie_turbo_challenge(self):
        self.event_flags["turbo_spawned"] = True; await self.broadcast("[EVENT] It's TURBO, the unbeatable B-Boy legend! Defeat him to earn his loyalty.", inverse=True)
        x, y = self.BOARD_SIZE // 2 - 1, self.BOARD_SIZE // 2 - 1
        if self.board[x][y].unit is not None: self.board[x][y].unit = None; self.create_unit("neutral", 'legend', x, y)
    async def play_movie_police_crackdown(self):
        self.event_flags["crackdown_active"] = 5; await self.broadcast("[EVENT] Wailing sirens! It's a city-wide police crackdown! For 5 turns, any crew on STREETS are at risk!", inverse=True)
    async def handle_police_crackdown(self):
        self.event_flags["crackdown_active"] -= 1
        await self.broadcast(f"[CRACKDOWN] The heat is on! {self.event_flags['crackdown_active']} turns left to stay clear!", inverse=True)
        for unit in [u for pid in self.active_players for u in self.units.get(pid, []) if self.board[u.x][u.y].terrain == 'street' and random.random() < 0.5]:
            await self.broadcast(f"[CRACKDOWN] {unit!r} gets chased off the streets by the cops!")
            self.board[unit.x][unit.y].unit = None
            if unit in self.units[unit.owner_id]: self.units[unit.owner_id].remove(unit)
        if self.event_flags["crackdown_active"] <= 0: await self.broadcast("The sirens fade. The crackdown is over.", inverse=True)
    def get_map_display(self, player_id):
        header = "    " + "".join([f"{chr(65+i)}   " for i in range(self.BOARD_SIZE)])
        map_str = [header]
        for y in range(self.BOARD_SIZE):
            row_str = f" {y+1:<2} ";
            for x in range(self.BOARD_SIZE): row_str += self.board[x][y].get_display(player_id)
            map_str.append(row_str)
        return "\n".join(map_str)
    async def eliminate_player(self, player_id, reason="eliminated"):
        if player_id in self.active_players:
            crew_num = self.player_map[player_id]; self.turn_manager.remove_player(player_id); self.active_players.remove(player_id)
            for unit in self.units.pop(player_id, []):
                if self.board[unit.x][unit.y].unit == unit: self.board[unit.x][unit.y].unit = None
            await self.broadcast(f"\n[SYSTEM] Crew {crew_num} has been {reason} from the game!\n", inverse=True)
            for pid in self.active_players: self.alliances[pid].discard(player_id); self.alliance_requests[pid].discard(player_id)
    async def check_for_eliminations(self):
        for player_id in list(self.active_players):
            if not self.units.get(player_id, []):
                hx, hy = self.hideouts[player_id]
                if self.board[hx][hy].owner_id != player_id: await self.eliminate_player(player_id, "wiped out and lost their hideout")

    def is_game_over(self):
        if len(self.active_players) <= 1:
            if self.active_players: self.game_over_message = f"The dust settles... Crew {self.player_map[self.active_players[0]]} runs the city!"
            else: self.game_over_message = "Total chaos! All crews have been eliminated."
            return True
        if self.active_players:
            first = self.active_players[0]; alliance_block = self.alliances.get(first, set()) | {first}
            if all(p_id in alliance_block for p_id in self.active_players):
                winner_names = ", ".join([f"Crew {self.player_map[pid]}" for pid in self.active_players])
                self.game_over_message = f"A new super-crew is formed! The {winner_names} alliance runs the city now!"
                return True
        if self.turn_manager.turns_left <= 0: self.game_over_message = "The sun comes up. The war ends in a bitter stalemate."; return True
        return False
    
    def get_status_for_player(self, player_id):
        self.rep[player_id] += sum(1 for col in self.board for tile in col if tile.owner_id == player_id)
        status = "\n" + self.get_map_display(player_id) + "\n" + "-"*37 + "\n"
        status += f"Your Rep: {int(self.rep[player_id])} | Crew: {self.player_map[player_id]} | Turns Left: {int(self.turn_manager.turns_left)}\n"
        ally_nums = [str(self.player_map[ally_id]) for ally_id in self.alliances.get(player_id, set())]
        if ally_nums: status += f"Allies: Crew {', '.join(ally_nums)}\n"
        status += "Rival Crews: " + ", ".join([f"C{self.player_map[pid]}: {len(self.units.get(pid,[]))}u" for pid in self.active_players if pid != player_id]) + "\n"
        status += "Your Crew:\n"
        for unit in self.units.get(player_id, []): status += f"  - {unit!r} ({unit.rank}) at {chr(65+unit.x)}{unit.y+1} | HP:{unit.health} Moves:{unit.moves_left}\n"
        status += "CMD: move, battle, recruit, fade, ally, betray, pass"
        return status
        
    def _get_bot_action(self, bot_id):
        my_units = self.units.get(bot_id, [])
        if not my_units: return "pass"
        if self.rep[bot_id] > 100 and random.random() < 0.5:
            hx, hy = self.hideouts[bot_id]
            if any(self.board[hx+dx][hy+dy].unit is None for dx,dy in self.DIRECTIONS if 0<=hx+dx<self.BOARD_SIZE and 0<=hy+dy<self.BOARD_SIZE):
                return f"recruit {random.choice(['b-boy', 'tagger'])}"
        unit = random.choice(my_units)
        if unit.unit_type in ['b-boy', 'legend']:
            for dx, dy in self.DIRECTIONS:
                nx, ny = unit.x + dx, unit.y + dy
                if 0 <= nx < self.BOARD_SIZE and 0 <= ny < self.BOARD_SIZE:
                    target_tile = self.board[nx][ny]
                    if target_tile.unit and target_tile.unit.owner_id != bot_id: return f"battle {unit!r} {target_tile.unit!r}"
        random.shuffle(self.DIRECTIONS)
        for dx, dy in self.DIRECTIONS:
            nx, ny = unit.x + dx, unit.y + dy
            if 0 <= nx < self.BOARD_SIZE and 0 <= ny < self.BOARD_SIZE and self.board[nx][ny].unit is None:
                pos_str = f"{chr(65+nx)}{ny+1}"; return f"move {unit!r} {pos_str}"
        return "pass"

    def process_command(self, player_id, command_str):
        parts = command_str.lower().split(); verb, args = (parts[0], parts[1:]) if parts else ('', [])
        for u in self.units.get(player_id, []): u.is_invisible = False
        if verb in ['ally', 'betray']:
            if self.is_single_player: return ["Alliances are not available in single-player mode."]
            if not args: return [f"Who do you want to {verb}? (e.g., {verb} 2)"]
            try: target_num = int(args[0]); target_id = next((pid for pid, num in self.player_map.items() if num == target_num), None)
            except (ValueError, IndexError): return ["Invalid crew number."]
            if not target_id or target_id not in self.active_players: return ["Invalid crew number."]
            if target_id == player_id: return [f"You can't {verb} yourself."]
            if verb == 'ally':
                if target_id in self.alliances[player_id]: return ["You are already allied."]
                if player_id in self.alliance_requests[target_id]:
                    self.alliances[player_id].add(target_id); self.alliances[target_id].add(player_id)
                    self.alliance_requests[target_id].remove(player_id)
                    return [f"The alliance between Crew {self.player_map[player_id]} and Crew {self.player_map[target_id]} is FORMED!"]
                else: self.alliance_requests[player_id].add(target_id); return [f"Crew {self.player_map[player_id]} sends an alliance request to Crew {self.player_map[target_id]}."]
            if verb == 'betray':
                if target_id not in self.alliances[player_id]: return ["You aren't allied with them."]
                self.alliances[player_id].remove(target_id); self.alliances[target_id].remove(player_id)
                return [f"Crew {self.player_map[player_id]} has BETRAYED Crew {self.player_map[target_id]}!"]
        if verb == 'pass': return [f"Crew {self.player_map[player_id]} holds their ground."]
        if verb == 'recruit':
            if not args: return ["Recruit what? (tagger, b-boy, lookout)"]
            unit_type = args[0]; costs = {'tagger': 50, 'b-boy': 100, 'lookout': 75}
            if unit_type not in costs or self.rep[player_id] < costs[unit_type]: return ["Unknown unit or not enough Rep."]
            hx, hy = self.hideouts[player_id]
            spawn_pos = next(((hx+dx, hy+dy) for dx, dy in self.DIRECTIONS if 0<=hx+dx<self.BOARD_SIZE and 0<=hy+dy<self.BOARD_SIZE and self.board[hx+dx][hy+dy].unit is None), None)
            if not spawn_pos: return ["Your hideout is blocked!"]
            self.rep[player_id] -= costs[unit_type]; new_unit = self.create_unit(player_id, unit_type, spawn_pos[0], spawn_pos[1])
            return [f"A new {unit_type}, {new_unit!r}, joins your crew!"]
        unit = self.find_unit_by_repr(args[0]) if args else None
        if not unit or unit.owner_id != player_id: return ["Invalid unit specified."]
        if unit.moves_left <= 0: return [f"{unit!r} has already acted."]
        if verb == 'move':
            pos = self.parse_pos(args[1]) if len(args) > 1 else None
            if not pos or (abs(unit.x-pos[0])+abs(unit.y-pos[1]))!=1 or self.board[pos[0]][pos[1]].unit is not None: return ["Invalid or occupied position."]
            self.board[unit.x][unit.y].unit = None; unit.set_position(pos[0], pos[1]); self.board[pos[0]][pos[1]].unit = unit; unit.moves_left -= 1
            msgs = [f"{unit!r} moves to {args[1].upper()}."]
            if unit.unit_type == 'tagger' and self.board[pos[0]][pos[1]].owner_id != player_id:
                vibes, promo = unit.gain_vibes(5 if self.board[pos[0]][pos[1]].owner_id else 2); msgs.extend([promo] if vibes and promo else [])
                self.board[pos[0]][pos[1]].owner_id = player_id; self.board[pos[0]][pos[1]].crew_num = self.player_map[player_id]
                msgs.append(f"{unit!r} throws up a tag, claiming the district!")
            return msgs
        if verb == 'battle':
            defender = self.find_unit_by_repr(args[1]) if len(args) > 1 else None
            if not defender or defender.owner_id == player_id or unit.unit_type not in ['b-boy', 'legend'] or (abs(unit.x-defender.x)+abs(unit.y-defender.y))!=1: return ["Invalid battle command."]
            if defender.owner_id != "neutral" and defender.owner_id in self.alliances[player_id]: return ["You cannot battle an allied crew!"]
            unit.moves_left -= 1; msgs = [f"{unit!r} challenges {defender!r} to a battle!"]
            atk_p = {'b-boy': 12, 'legend': 18}[unit.unit_type] + (5 if unit.rank != "Rookie" else 0)
            def_p = {'tagger': 5, 'b-boy': 8, 'lookout': 3, 'legend': 15, 'train_car':0}[defender.unit_type] + (3 if defender.rank != "Rookie" else 0)
            damage = max(0, (atk_p + random.randint(1,6)) - (def_p + random.randint(1,6))); defender.health -= damage
            msgs.append(f"The clash is epic! {defender!r} takes {damage} damage.")
            if defender.health <= 0:
                msgs.append(f"{defender!r} is wiped out!")
                if defender.owner_id == "neutral":
                    if defender.unit_type == "train_car": msgs.append(f"Crew {self.player_map[player_id]} tags the All-City Express and earns 500 Rep!"); self.rep[player_id]+=500
                    if defender.unit_type == "legend": msgs.append(f"{unit!r} defeated the legend! TURBO is impressed and joins your crew!"); self.create_unit(player_id, 'legend', defender.x, defender.y)
                else: vibes, promo = unit.gain_vibes(10); msgs.extend([promo] if vibes and promo else []); self.units[defender.owner_id].remove(defender)
                self.board[defender.x][defender.y].unit = None
            return msgs
        if verb == 'fade' and unit.unit_type == 'tagger' and unit.special_cooldown == 0:
            unit.moves_left = 0; unit.special_cooldown = 3; unit.is_invisible = True; return [f"{unit!r} melts into the shadows, becoming invisible!"]
        return ["Invalid command for that unit."]
    def find_unit_by_repr(self, r_str):
        r_str = r_str.lower()
        for p_id in list(self.units.keys()):
            for unit in self.units.get(p_id, []):
                if repr(unit).lower() == r_str: return unit
        for tile in [t for row in self.board for t in row if t.unit and t.unit.owner_id == "neutral"]:
            if repr(tile.unit).lower() == r_str: return tile.unit
        return None
    def parse_pos(self, p):
        if len(p) < 2: return None
        try: x, y = ord(p[0].lower()) - ord('a'), int(p[1:]) - 1
        except (ValueError, TypeError): return None
        if 0 <= x < self.BOARD_SIZE and 0 <= y < self.BOARD_SIZE: return x, y
        return None
    async def run_game(self):
        self.DIRECTIONS = [(0,1), (1,0), (-1,0), (0,-1)]; await self.broadcast(self.get_initial_status())
        while not self.is_game_over():
            await self.check_for_events();
            if self.is_game_over(): break
            player_id = self.turn_manager.current_player_id
            if player_id not in self.active_players: self.turn_manager.next_turn(); continue
            for unit in self.units.get(player_id, []): unit.moves_left = 1
            command_str = ""
            if self.is_single_player and player_id.startswith("Bot_"):
                await asyncio.sleep(1.5); command_str = self._get_bot_action(player_id)
                await self.broadcast(f"Crew {self.player_map[player_id]} is making their move...", inverse=True)
            else:
                writer, reader = self.players[player_id], self.player_readers[player_id]
                if writer.is_closing(): await self.eliminate_player(player_id, "disconnected"); continue
                await self._display_text(writer, reader, self.get_status_for_player(player_id))
                prompt = self._format_prompt(f"Orders for Crew {self.player_map[player_id]} > ")
                command_str = await utils.get_input_socket(reader, writer, prompt)
            result_messages = self.process_command(player_id, command_str)
            await self.broadcast("\n".join(result_messages))
            await self.check_for_eliminations()
            self.turn_manager.next_turn()