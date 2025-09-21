# --- File: prowrestling_mod.py (Breakin' Battles: Royale - FINAL COMBO Edition) ---
import asyncio
import random
import math
import textwrap
from utils import atascii_mod as utils

class TurnManager:
    """Manages the turn order for active players, allowing for removal."""
    def __init__(self, player_ids):
        self.player_ids = list(player_ids)
        self.current_turn_index = 0
        self.current_player_id = self.player_ids[0] if self.player_ids else None

    def next_turn(self):
        if not self.player_ids:
            self.current_player_id = None
            return
        self.current_turn_index = (self.current_turn_index + 1) % len(self.player_ids)
        self.current_player_id = self.player_ids[self.current_turn_index]

    def remove_player(self, player_id):
        if player_id not in self.player_ids:
            return
        
        current_player_pos = self.player_ids.index(self.current_player_id)
        removed_player_pos = self.player_ids.index(player_id)
        if removed_player_pos < current_player_pos:
            self.current_turn_index -= 1

        self.player_ids.remove(player_id)

        if not self.player_ids:
            self.current_player_id = None
            self.current_turn_index = 0
        else:
            self.current_turn_index %= len(self.player_ids)
            self.current_player_id = self.player_ids[self.current_turn_index]

class GameState:
    """Manages the 4-team breakdance battle royale with a deep combo system."""
    def __init__(self, players, player_readers):
        self.players, self.player_readers = players, player_readers
        self.active_players = list(players.keys())
        self.player_map = {pid: i+1 for i, pid in enumerate(self.active_players)}

        self.is_single_player = len(self.active_players) == 1
        if self.is_single_player:
            for i in range(3): # Add 3 Bots
                bot_id = f"Bot_{i+1}"
                self.players[bot_id] = None; self.player_readers[bot_id] = None
                self.active_players.append(bot_id)
                self.player_map[bot_id] = len(self.active_players)
        
        self.turn_manager = TurnManager(self.active_players)
        
        self.game_phase = "archetype_select"
        self.archetypes = {}
        self.flow = {pid: 100 for pid in self.active_players}
        self.status = {pid: {"stunned": 0, "combo_name": None, "combo_step": 0, "blocking": 0, "off-beat": 0} for pid in self.active_players}
        self.team_hype = {pid: 250 for pid in self.active_players}
        self.active_teams = list(self.active_players)
        self.alliances = {pid: set() for pid in self.active_players}
        self.alliance_requests = {pid: set() for pid in self.active_players}
        self.game_over_message = ""
        self._initialize_moves()

    # --- NEW FORMATTING AND PAGINATION HELPERS ---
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
        if len(text) < 30:
            return text + chr(155)
        return f" {text.ljust(35)} "

    def _initialize_moves(self):
        self.moves = {
            "boast": {"arch": "all", "flow": -30, "miss": 0, "desc": "Regain 30 Flow."}, "block": {"arch": "all", "flow": 15, "miss": 0, "effect": ("blocking", 1), "desc": "Take 70% less damage."},
            "sweep": {"arch": "power", "flow": 20, "dmg": 20, "miss": 0.15, "effect": ("combo_start", "groundshaker"), "desc": "A powerful leg sweep that sets up a bigger hit."}, "stomp": {"arch": "power", "flow": 25, "dmg": 25, "miss": 0.20, "effect": ("combo_finish", "groundshaker", 1), "desc": "FINISHER: If target was swept, this deals bonus damage and causes Off-Beat."}, "jab": {"arch": "power", "flow": 10, "dmg": 12, "miss": 0.05, "desc": "A quick, sharp jab."}, "flare": {"arch": "power", "flow": 35, "dmg": 40, "miss": 0.30, "desc": "A flashy, high-damage flare."}, "windmill": {"arch": "power", "flow": 50, "dmg": 60, "miss": 0.40, "effect": ("self_stun", 1), "desc": "Classic, devastating, but leaves you dizzy."},
            "point": {"arch": "locker", "flow": 12, "dmg": 8, "miss": 0.10, "effect": ("combo_start", "lockdown"), "desc": "A sharp point that sets up a full lock."}, "lock": {"arch": "locker", "flow": 22, "dmg": 15, "miss": 0.15, "effect": ("combo_finish", "lockdown", 1), "desc": "FINISHER: If target was pointed at, this has a very high chance to Stun."}, "wristroll": {"arch": "locker", "flow": 18, "dmg": 12, "miss": 0.10, "effect": ("disarm", 2), "desc": "Prevents the target from using defensive moves."}, "skeeter-rabbit": {"arch": "locker", "flow": 30, "dmg": 25, "miss": 0.20, "desc": "A quick, stylish combo."},
            "6step": {"arch": "footwork", "flow": 8, "dmg": 7, "miss": 0.05, "effect": ("combo_start", "flow-motion"), "desc": "STARTER: The foundation of all fresh footwork."}, "swipe": {"arch": "footwork", "flow": 10, "dmg": 9, "miss": 0.05, "effect": ("combo_link", "flow-motion", 1), "desc": "LINKER: A smooth swipe that continues your combo."}, "freeze": {"arch": "footwork", "flow": 20, "dmg": 15, "miss": 0.10, "effect": ("combo_finish", "flow-motion", 2), "desc": "FINISHER: A stylish freeze that deals massive bonus damage if the combo is complete."}, "toprock": {"arch": "footwork", "flow": 15, "dmg": 10, "miss": 0.05, "effect": ("flow_steal", 5), "desc": "A stylish entry that saps a little of the rival's Flow."},
        }
    
    async def broadcast(self, message, inverse=False, delay=0.5):
        if delay > 0: await asyncio.sleep(delay)
        display_tasks = []
        for pid in self.active_teams:
            writer, reader = self.players.get(pid), self.player_readers.get(pid)
            if writer and not writer.is_closing() and reader:
                task = asyncio.create_task(self._display_text(writer, reader, message, inverse))
                display_tasks.append(task)
        if display_tasks: await asyncio.gather(display_tasks)

    def is_game_over(self):
        if len(self.active_teams) <= 1:
            winner = self.active_teams[0] if self.active_teams else None
            if winner: self.game_over_message = f"Crew {self.player_map[winner]} is the undisputed champion!"
            else: self.game_over_message = "All crews have been eliminated!"
            return True
        if self.active_teams:
            first_survivor = self.active_teams[0]
            alliance_block = self.alliances.get(first_survivor, set()) | {first_survivor}
            if all(team_id in alliance_block for team_id in self.active_teams):
                winner_names = ", ".join([f"Crew {self.player_map[pid]}" for pid in self.active_teams])
                self.game_over_message = f"The battle ends! The {winner_names} alliance reigns supreme!"
                return True
        return False

    def get_status_for_player(self, player_id):
        status = "\nBATTLE ROYALE STATUS:\n"
        for pid in self.active_players:
             team_status = "ELIMINATED" if pid not in self.active_teams else f"{self.team_hype[pid]} Hype"
             status += f"  - Crew {self.player_map[pid]} ({self.archetypes.get(pid, '???').capitalize()}): {team_status}\n"
        status += f"\n--- YOUR STATUS (Crew {self.player_map[player_id]}) ---\n"
        status += f"Flow: {self.flow[player_id]} | Archetype: {self.archetypes.get(player_id, 'N/A').upper()}\n"
        ally_nums = [str(self.player_map[ally_id]) for ally_id in self.alliances[player_id]]
        if ally_nums: status += f"Allies: Crew {', '.join(ally_nums)}\n"
        p_status = self.status[player_id]
        status_list = [s.upper() for s, v in p_status.items() if isinstance(v, int) and v > 0 and s not in ["combo_step"]]
        if p_status.get('combo_step', 0) > 0: status_list.append(f"COMBO: {p_status['combo_name']} ({p_status['combo_step']})")
        if status_list: status += f"Status: {', '.join(status_list)}\n"
        status += "--- MOVE LIST ---\n"
        arch = self.archetypes.get(player_id)
        for name, move in self.moves.items():
            if move['arch'] == 'all' or move['arch'] == arch:
                status += f"  - {name}: {move['desc']}\n"
        status += "--- SOCIAL ---\n  - ally <crew_num>: Propose or accept an alliance.\n  - betray <crew_num>: Break an alliance.\n"
        return status
        
    def _get_bot_action(self, bot_id):
        bot_arch = self.archetypes[bot_id]
        possible_moves = [name for name, move in self.moves.items() if (move['arch'] == 'all' or move['arch'] == bot_arch) and self.flow[bot_id] >= move.get('flow', 0) and "dmg" in move]
        if not possible_moves: return "boast"
        move_choice = random.choice(possible_moves)
        possible_targets = [pid for pid in self.active_teams if pid != bot_id]
        if not possible_targets: return "boast"
        target_id = random.choice(possible_targets); target_num = self.player_map[target_id]
        return f"{move_choice} {target_num}"

    async def select_archetype(self, player_id):
        if self.is_single_player and player_id.startswith("Bot_"):
            self.archetypes[player_id] = random.choice(['power', 'locker', 'footwork']); return
        writer, reader = self.players[player_id], self.player_readers[player_id]
        prompt = self._format_prompt("Choose your crew's style: (P)ower, (L)ocker, or (F)ootwork > ")
        while not self.archetypes.get(player_id):
            choice = await utils.prompt_for_input(reader, writer, prompt)
            choice = choice.lower()
            if choice.startswith('p'): self.archetypes[player_id] = 'power'
            elif choice.startswith('l'): self.archetypes[player_id] = 'locker'
            elif choice.startswith('f'): self.archetypes[player_id] = 'footwork'
            else: await self._display_text(writer, reader, "Invalid choice. Try again.")
        msg = f"Your crew will battle with the '{self.archetypes[player_id].upper()}' style!"
        await self._display_text(writer, reader, msg, inverse=True)
    
    async def run_game(self):
        await self.broadcast("The DJ drops the needle... Let the battle begin!", inverse=True)
        selection_tasks = {pid: asyncio.create_task(self.select_archetype(pid)) for pid in self.active_players}
        await asyncio.gather(*selection_tasks.values())
        await self.broadcast("All crews have chosen their style. It's time to battle!", delay=2)
        self.game_phase = "battle"
        
        while not self.is_game_over():
            player_id = self.turn_manager.current_player_id
            if not player_id: break
            if self.is_single_player and player_id.startswith("Bot_"):
                await asyncio.sleep(1.5)
                command_str = self._get_bot_action(player_id)
                await self.broadcast(f"Crew {self.player_map[player_id]} is making a move...", inverse=True)
            else:
                writer, reader = self.players[player_id], self.player_readers[player_id]
                if writer.is_closing():
                    if player_id in self.active_teams: self.active_teams.remove(player_id)
                    self.turn_manager.remove_player(player_id)
                    await self.broadcast(f"Crew {self.player_map[player_id]} has left the battle!", inverse=True); continue
                for s in ["stunned", "blocking", "off-beat"]: self.status[player_id][s] = max(0, self.status[player_id][s] - 1)
                await self._display_text(writer, reader, self.get_status_for_player(player_id))
                prompt = self._format_prompt(f"Action for Crew {self.player_map[player_id]} > ")
                command_str = await utils.get_input_socket(reader, writer, prompt)
            
            result_messages = self.process_command(player_id, command_str)
            if result_messages: await self.broadcast(" ".join(result_messages))

            eliminated_teams = [pid for pid, hype in self.team_hype.items() if hype <= 0 and pid in self.active_teams]
            for team_id in eliminated_teams:
                if team_id in self.active_teams:
                    self.active_teams.remove(team_id)
                    self.turn_manager.remove_player(team_id)
                    await self.broadcast(f"Crew {self.player_map[team_id]} has been eliminated!", inverse=True)
                    for pid in self.active_players:
                        self.alliances[pid].discard(team_id); self.alliance_requests[pid].discard(team_id)
            self.turn_manager.next_turn()

    def process_command(self, player_id, command_str):
        parts = command_str.lower().split(); verb, args = (parts[0], parts[1:]) if parts else ('', [])
        target_id = None
        if args:
            try: target_id = next((pid for pid, num in self.player_map.items() if num == int(args[0]) and pid in self.active_teams), None)
            except (ValueError, IndexError): pass
        
        if verb in ['ally', 'betray']:
            if self.is_single_player: return ["Alliances are not available in single-player mode."]
            if not target_id: return [f"Who do you want to {verb}? (e.g., {verb} 2)"]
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
                return [f"In a shocking turn, Crew {self.player_map[player_id]} has BETRAYED Crew {self.player_map[target_id]}!"]

        messages = [f"Crew {self.player_map[player_id]} ({self.archetypes.get(player_id, '???').capitalize()}):"]
        if self.status[player_id].get('stunned', 0) > 0:
            messages.append("is STUNNED and can't move!"); self.status[player_id]['combo_step'] = 0; self.status[player_id]['combo_name'] = None
            return messages
        if verb not in self.moves: return ["That's a wack move. Check the move list."]
        move = self.moves[verb]
        if move['arch'] != 'all' and move['arch'] != self.archetypes.get(player_id): return ["That move isn't your style!"]
        if self.flow[player_id] < move.get('flow', 0): return ["You're out of breath! Not enough Flow!"]

        is_combo_move, bonus_damage, bonus_effect, break_combo = False, 0, None, True
        p_combo_name, p_combo_step = self.status[player_id].get('combo_name'), self.status[player_id].get('combo_step', 0)
        if 'effect' in move and isinstance(move['effect'], tuple):
            effect_type = move['effect'][0]
            if effect_type == "combo_start":
                combo_name = move['effect'][1]; self.status[player_id]['combo_name'] = combo_name; self.status[player_id]['combo_step'] = 1
                messages.append(f"starts the '{combo_name}' combo!"); is_combo_move = True; break_combo = False
            elif effect_type in ["combo_link", "combo_finish"]:
                combo_name, required_step = move['effect'][1], move['effect'][2]
                is_combo_move = True
                if p_combo_name == combo_name and p_combo_step == required_step:
                    if effect_type == "combo_link": self.status[player_id]['combo_step'] += 1; messages.append(f"continues the combo!"); break_combo = False
                    elif effect_type == "combo_finish":
                        messages.append(f"COMBO FINISHER! The '{p_combo_name}' combo is complete!")
                        if p_combo_name == "groundshaker": bonus_damage = 30; bonus_effect = ("off-beat", 2)
                        if p_combo_name == "lockdown": bonus_effect = ("stunned", 2)
                        if p_combo_name == "flow-motion": bonus_damage = 50
                        break_combo = True
                else: messages.append("breaks their rhythm! The combo fails!"); break_combo = True
        if break_combo: self.status[player_id]['combo_step'] = 0; self.status[player_id]['combo_name'] = None

        self.flow[player_id] -= move.get('flow', 0)
        if random.random() < move.get('miss', 0): messages.append(f"goes for a {verb}... but stumbles! The move MISSES!"); return messages
        if "dmg" not in move:
            if verb == "boast": self.flow[player_id] = min(100, self.flow[player_id] + 30)
            if 'effect' in move and move['effect'][0] == 'blocking': self.status[player_id]['blocking'] = move['effect'][1]
            messages.append(f"uses {verb}!"); return messages
        if "dmg" in move:
            if not target_id: return [f"Who do you want to use {verb} on? (e.g., {verb} 2)"]
            if target_id == player_id: return ["You can't target yourself!"]
            if target_id in self.alliances[player_id]: return ["You cannot attack an ally!"]
            damage = move['dmg'] + bonus_damage
            if self.status[target_id].get('blocking', 0) > 0:
                damage = int(damage * 0.3); messages.append(f"The move is partially blocked!")
            self.team_hype[target_id] = max(0, self.team_hype[target_id] - damage)
            messages.append(f"unleashes a {verb} on Crew {self.player_map[target_id]}, dealing {damage} Hype damage!")
            if bonus_effect:
                effect_name, effect_duration = bonus_effect
                self.status[target_id][effect_name] = effect_duration
                messages.append(f"The powerful combo leaves Crew {self.player_map[target_id]} {effect_name.upper()}!")
        return messages