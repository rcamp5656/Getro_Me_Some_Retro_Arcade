# --- File: doors/labyrinth_mod.py (The Labyrinth of Logic) ---
import asyncio
import random
import textwrap
from utils import atascii_mod as utils

class TurnManager:
    """Manages the turn order for the 4 crew members."""
    def __init__(self, player_ids):
        self.player_ids = list(player_ids)
        self.current_turn_index = 0
        self.current_player_id = self.player_ids[0] if self.player_ids else None

    def next_turn(self):
        if not self.player_ids: return
        self.current_turn_index = (self.current_turn_index + 1) % len(self.player_ids)
        self.current_player_id = self.player_ids[self.current_turn_index]

class GameState:
    """Manages the 4-player co-op puzzle adventure inside the Logic Core."""
    def __init__(self, players, player_readers):
        self.players = players
        self.player_readers = player_readers
        self.active_players = list(players.keys())

        self.is_single_player = len(self.active_players) == 1
        if self.is_single_player:
            self.turn_manager = None # No turns in SP
        else:
            self.turn_manager = TurnManager(self.active_players)
            roles = ["Architect", "Conduit", "Analyst", "Bridge"]
            random.shuffle(roles)
            self.player_roles = {pid: roles.pop() for pid in self.active_players}
        
        self.team_location = "entry-hub"
        self.mission_stage = 0
        self.game_over_message = ""
        self._initialize_labyrinth()

    # --- NEW FORMATTING AND PAGINATION HELPERS ---
    def _format_and_paginate(self, text, line_width=35, page_height=22):
        if not isinstance(text, str): text = str(text)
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

    def _initialize_labyrinth(self):
        self.nodes = {
            "entry-hub": {"name": "Entry Hub", "desc": "You materialize in a vast, quiet space of glowing lines. A single, massive data-gate looms to the [north]. It is currently inert.", "exits": {"north": "firewall-node"}, "puzzle_state": {"gate_powered": False}},
            "firewall-node": {"name": "Firewall Node", "desc": "This chamber is dominated by a shimmering wall of cryptographic light - a Firewall. Three colored energy conduits [red, green, blue] are on the floor. A gateway lies to the [north].", "exits": {"south": "entry-hub", "north": "core-chamber"}, "puzzle_state": {"pattern": random.sample(["red", "blue", "green"], 3), "input_sequence": [], "solved": False, "analyst_scan_data": "Firewall integrity is 100%. Requires a sequential three-color energy input to disarm.", "architect_scan_data": "The northern gateway is locked by the Firewall. The southern exit is stable."}},
            "core-chamber": {"name": "Logic Core Chamber", "desc": "You've reached the heart of the Labyrinth. A colossal, pulsating crystal of pure data floats in the center. It seems stable... for now.", "exits": {}, "puzzle_state": {}}
        }

    async def broadcast(self, message, inverse=False, delay=0.5):
        if delay > 0: await asyncio.sleep(delay)
        display_tasks = []
        for pid in self.active_players:
            writer = self.players.get(pid); reader = self.player_readers.get(pid)
            if writer and not writer.is_closing() and reader:
                task = asyncio.create_task(self._display_text(writer, reader, message, inverse))
                display_tasks.append(task)
        if display_tasks: await asyncio.gather(display_tasks)

    async def get_initial_status(self):
        initial_msg = "Connection established. Welcome, Shaper(s). The Logic Core requires stabilization."
        if not self.is_single_player:
            for pid, role in self.player_roles.items():
                writer = self.players[pid]; reader = self.player_readers[pid]
                await self._display_text(writer, reader, f"Your assigned function is: {role}.", inverse=True)
        else:
            pid = self.active_players[0]; writer = self.players[pid]; reader = self.player_readers[pid]
            await self._display_text(writer, reader, "You are a universal Shaper, with access to all functions.", inverse=True)
        return initial_msg

    def is_game_over(self):
        if self.mission_stage == -1: self.game_over_message = "Critical logic failure. The Core has collapsed. Mission failed."; return True
        if self.mission_stage == 99: self.game_over_message = "The Logic Core is stabilized. Your work is done, Shapers. Excellent work."; return True
        return False

    def get_status_for_player(self, player_id):
        location_key = self.team_location; node = self.nodes[location_key]
        if self.is_single_player:
            status = f"\n--- UNIVERSAL SHAPER INTERFACE --- LOCATION: {node['name']} ---\n{node['desc']}\n"
            exits_info = [f"[{d.upper()}] to {self.nodes[k]['name']}" for d, k in node['exits'].items()]
            status += "Architect Scan: Exits are -> " + ", ".join(exits_info) + "\n"
            if "architect_scan_data" in node.get("puzzle_state", {}): status += f"Analysis: {node['puzzle_state']['architect_scan_data']}\n"
            if location_key == "firewall-node": status += "Energy Flow: Conduits for [RED], [GREEN], [BLUE] are active.\n"
            elif location_key == "entry-hub": status += "Energy Flow: A raw energy stream is available to be channeled.\n"
            if "analyst_scan_data" in node.get('puzzle_state', {}): status += f"Analysis: {node['puzzle_state']['analyst_scan_data']}\n"
            status += "COMMANDS: go, scan, channel, decompile"
            return status

        role = self.player_roles[player_id]
        status = f"\n--- {role.upper()} INTERFACE --- LOCATION: {node['name']} ---\n{node['desc']}\n"
        if role == "Architect":
            exits_info = [f"[{d.upper()}] to {self.nodes[k]['name']}" for d, k in node['exits'].items()]
            status += "Architect Scan: Exits are -> " + ", ".join(exits_info) + "\n"
            if "architect_scan_data" in node.get("puzzle_state", {}): status += f"Analysis: {node['puzzle_state']['architect_scan_data']}\n"
            status += "COMMANDS: scan, go <dir>"
        elif role == "Conduit":
            if location_key == "firewall-node": status += "Energy Flow: Conduits for [RED], [GREEN], [BLUE] are active.\n"
            elif location_key == "entry-hub": status += "Energy Flow: A raw energy stream is available to be channeled.\n"
            status += "COMMANDS: channel <color> into <object>, go <dir>"
        elif role == "Analyst":
            if "analyst_scan_data" in node.get('puzzle_state', {}): status += f"Analysis: {node['puzzle_state']['analyst_scan_data']}\n"
            status += "COMMANDS: decompile <object>, go <dir>"
        elif role == "Bridge": status += "COMMANDS: go <dir>"
        return status
        
    def process_command(self, player_id, command_str):
        role = "Shaper" if self.is_single_player else self.player_roles[player_id]
        parts = command_str.lower().split(); verb, args = (parts[0], parts[1:]) if parts else ('', [])
        location = self.team_location; node = self.nodes[location]

        if verb == "go" and args:
            direction = args[0]
            if direction in node["exits"]:
                dest_key = node['exits'][direction]
                if location == "entry-hub" and not node['puzzle_state']['gate_powered']: return ["The data-gate to the north is inert."]
                if location == "firewall-node" and not node['puzzle_state']['solved']: return ["The gateway to the Core Chamber is locked by the Firewall."]
                self.team_location = dest_key
                return [f"The entire team transits {direction.upper()} to the {self.nodes[dest_key]['name']}."]
            return ["Invalid exit."]
        
        if role in ["Architect", "Shaper"] and verb == "scan": return ["Scanning... Map data refreshed."]
        if role in ["Conduit", "Shaper"] and verb == "channel" and len(args) >= 3 and args[1] == "into":
            color, obj = args[0], args[2]
            if location == "entry-hub" and obj == "gate":
                node["puzzle_state"]["gate_powered"] = True
                return ["You channel raw energy into the data-gate... It hums to life and opens!"]
            if location == "firewall-node" and obj == "firewall":
                if color not in ["red", "green", "blue"]: return ["Invalid energy color."]
                ps = node['puzzle_state']
                ps['input_sequence'].append(color)
                messages = [f"You channel [{color.upper()}] energy into the Firewall. It hums expectantly."]
                if ps['input_sequence'] == ps['pattern'][:len(ps['input_sequence'])]:
                    messages.append("The Firewall emits a positive chime.")
                    if len(ps['input_sequence']) == len(ps['pattern']):
                        ps['solved'] = True
                        messages.append("SEQUENCE ACCEPTED! The Firewall dissolves! The path north is open!")
                else: messages.append("SEQUENCE REJECTED! The Firewall buzzes harshly and resets!"); ps['input_sequence'] = []
                return messages
            return ["Cannot channel energy into that object here."]
        if role in ["Analyst", "Shaper"] and verb == "decompile" and args and location == "firewall-node" and args[0] == "firewall":
            pattern_str = "-".join(node['puzzle_state']['pattern']).upper()
            return [f"Decompiling the Firewall encryption... Pattern found! The required sequence is: [{pattern_str}]"]
        
        return [f"Invalid command."]

    async def run_game(self):
        await self.broadcast(await self.get_initial_status())
        
        if self.is_single_player:
            player_id = self.active_players[0]
            writer, reader = self.players.get(player_id), self.player_readers.get(player_id)
            while not self.is_game_over():
                if not writer or writer.is_closing(): self.mission_stage = -1; break
                await self._display_text(writer, reader, self.get_status_for_player(player_id))
                prompt = self._format_prompt(f"Action, Shaper > ")
                command_str = await utils.get_input_socket(reader, writer, prompt)
                result_messages = self.process_command(player_id, command_str)
                await self.broadcast("\n".join(result_messages))
                if self.team_location == "core-chamber": self.mission_stage = 99
        else:
            while not self.is_game_over():
                player_id = self.turn_manager.current_player_id
                writer, reader = self.players.get(player_id), self.player_readers.get(player_id)
                if not writer or writer.is_closing():
                    self.mission_stage = -1
                    await self.broadcast("A Shaper has disconnected. The link is unstable... Core collapse is imminent!", inverse=True)
                    continue
                
                await self._display_text(writer, reader, self.get_status_for_player(player_id))
                prompt = self._format_prompt(f"Action, {self.player_roles[player_id]} > ")
                command_str = await utils.get_input_socket(reader, writer, prompt)
                result_messages = self.process_command(player_id, command_str)
                await self.broadcast("\n".join(result_messages))
                if self.team_location == "core-chamber":
                    self.mission_stage = 99
                    await self.broadcast("You have reached the Logic Core.", delay=2)
                    await self.broadcast("LOGIC CORE: Stability reached. System integrity at 100%.", True, 2)
                self.turn_manager.next_turn()