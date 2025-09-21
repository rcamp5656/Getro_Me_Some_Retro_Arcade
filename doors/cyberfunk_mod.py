# --- File: doors/cyberfunk_mod.py (Cyberfunk 2085: Corporate Takeover) ---
import asyncio
import random
import textwrap
from utils import atascii_mod as utils

class Agent:
    """Represents a corporate operative."""
    def __init__(self, owner_id, agent_type, agent_id):
        self.owner_id, self.agent_type, self.agent_id = owner_id, agent_type, agent_id
        self.location = "HQ" # District name
    def __repr__(self):
        return f"{self.agent_type.capitalize()}-{self.agent_id}"

class District:
    """Represents a city district on the map."""
    def __init__(self, name):
        self.name = name
        self.controller = None # Player ID of the controlling corp

class TurnManager:
    """Manages the turn order for the 4 players."""
    def __init__(self, player_ids, max_turns=20):
        self.player_ids, self.turns_left = list(player_ids), max_turns
        self.current_turn_index, self.current_player_id = 0, self.player_ids[0] if self.player_ids else None
    def next_turn(self):
        if not self.player_ids: return
        self.current_turn_index = (self.current_turn_index + 1) % len(self.player_ids)
        self.current_player_id = self.player_ids[self.current_turn_index]
        if self.current_turn_index == 0: self.turns_left -= 1

class GameState:
    """Manages the 4-way corporate war."""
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

        self.turn_manager = TurnManager(self.active_players)
        
        self.creds = {pid: 100 for pid in self.active_players}
        self.districts = {name.lower().replace(" ","-"): District(name) for name in ["Uptown", "Downtown", "The Docks", "Neon Alley", "Sub-Sector 9"]}
        self.agents = {pid: [] for pid in self.active_players}
        
        self.alliances = {pid: set() for pid in self.active_players}
        self.alliance_requests = {pid: set() for pid in self.active_players}
        
        self.game_over_message = ""
        self.agent_counter = 0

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
        return "The board is set. The neon glow of Neo-Kyoto reflects in your chrome eyes. It's time for a hostile takeover."

    def is_game_over(self):
        for pid in self.active_players:
            controlled_districts = [d for d in self.districts.values() if d.controller == pid]
            if len(controlled_districts) >= 3:
                self.game_over_message = f"CEO {pid[:6]} has achieved a corporate monopoly, controlling a majority of Neo-Kyoto!"
                return True
        if self.active_players and len(self.active_players) > 1:
            first_survivor = self.active_players[0]
            alliance_block = self.alliances.get(first_survivor, set()) | {first_survivor}
            if all(p_id in alliance_block for p_id in self.active_players):
                winner_names = ", ".join([f"Corp {self.player_map[p]}" for p in self.active_players])
                self.game_over_message = f"A new corporate syndicate is formed! The {winner_names} alliance has taken over Neo-Kyoto!"
                return True
        if self.turn_manager.turns_left <= 0:
            self.game_over_message = "The fiscal year ends in a stalemate. No single corporation reigns supreme."
            return True
        return False
        
    def get_status_for_player(self, player_id):
        status = f"\n--- CORP REPORT: CEO {player_id[:6]} (Corp {self.player_map[player_id]}) --- Creds: {self.creds[player_id]} ---\n"
        status += "Districts of Neo-Kyoto:\n"
        for key, d in self.districts.items():
            controller_pid = d.controller
            control = f"Controlled by Corp {self.player_map[controller_pid]}" if controller_pid else "Uncontrolled"
            agents_here = [str(a) for pid in self.active_players for a in self.agents[pid] if a.location == key]
            status += f"  - {d.name} ({key}): {control}. Agents: {', '.join(agents_here) or 'None'}\n"
        your_agents = [f"{a!r} (at {a.location})" for a in self.agents[player_id]]
        status += "Your Agents: " + (', '.join(your_agents) or "None") + "\n"
        ally_nums = [str(self.player_map[ally_id]) for ally_id in self.alliances[player_id]]
        if ally_nums: status += f"Allies: Corp {', '.join(ally_nums)}\n"
        status += "COMMANDS: hire <type>, deploy <id> to <dist>, op <type> on <target>, ally <corp_num>, betray <corp_num>"
        return status
        
    def _get_bot_action(self, bot_id):
        if self.creds[bot_id] >= 50 and len(self.agents[bot_id]) < 4:
             return f"hire {random.choice(['exec', 'netrunner', 'fixer'])}"
        agents_at_hq = [a for a in self.agents[bot_id] if a.location == "HQ"]
        if agents_at_hq:
            agent_to_deploy = agents_at_hq[0]; target_district = random.choice(list(self.districts.keys()))
            return f"deploy {agent_to_deploy.agent_id} to {target_district}"
        agents_in_field = [a for a in self.agents[bot_id] if a.location != "HQ"]
        if agents_in_field:
            agent = random.choice(agents_in_field); district = self.districts[agent.location]
            if not district.controller and agent.agent_type == 'exec':
                 return f"op takeover on {agent.location}"
            if district.controller and district.controller != bot_id and agent.agent_type == 'netrunner':
                return f"op datamine on {agent.location}"
        return "pass"

    def process_command(self, player_id, command_str):
        parts = command_str.lower().split(); verb, args = (parts[0], parts[1:]) if parts else ('', [])
        if verb == "pass": return [f"CEO {player_id[:6]} holds their position."]
        if verb in ['ally', 'betray']:
            if self.is_single_player: return ["Alliances are not available in single-player mode."]
            if not args: return [f"Who do you want to {verb}? (e.g., {verb} 2)"]
            try: target_num = int(args[0]); target_id = next((pid for pid, num in self.player_map.items() if num == target_num), None)
            except (ValueError, IndexError): return ["Invalid corporation number."]
            if not target_id or target_id not in self.active_players: return ["Invalid corporation number."]
            if target_id == player_id: return [f"You can't {verb} yourself."]
            if verb == 'ally':
                if target_id in self.alliances[player_id]: return ["You are already allied."]
                if player_id in self.alliance_requests[target_id]:
                    self.alliances[player_id].add(target_id); self.alliances[target_id].add(player_id)
                    self.alliance_requests[target_id].remove(player_id)
                    return [f"A corporate merger is complete! Corp {self.player_map[player_id]} and Corp {self.player_map[target_id]} are now allied!"]
                else: self.alliance_requests[player_id].add(target_id); return [f"Corp {self.player_map[player_id]} sends a merger proposal to Corp {self.player_map[target_id]}."]
            if verb == 'betray':
                if target_id not in self.alliances[player_id]: return ["You aren't allied with them."]
                self.alliances[player_id].remove(target_id); self.alliances[target_id].remove(player_id)
                return [f"Hostile takeover! Corp {self.player_map[player_id]} has betrayed Corp {self.player_map[target_id]}!"]
        if verb == "hire" and args:
            agent_type = args[0]; costs = {"exec": 40, "netrunner": 50, "fixer": 50}
            if agent_type not in costs: return [f"Invalid agent type."]
            cost = costs[agent_type]
            if self.creds[player_id] < cost: return ["Insufficient Creds."]
            self.creds[player_id] -= cost; self.agent_counter += 1
            new_agent = Agent(player_id, agent_type, self.agent_counter); self.agents[player_id].append(new_agent)
            return [f"Hired {new_agent!r} for {cost} Creds. They await deployment at HQ."]
        elif verb == "deploy" and len(args) >= 3 and args[1] == "to":
            agent_id_str, district_key = args[0], args[2]
            try:
                agent_num = int("".join(filter(str.isdigit, agent_id_str))) if agent_id_str.isdigit() else int(agent_id_str)
                agent = next((a for a in self.agents[player_id] if a.agent_id == agent_num), None)
            except (ValueError, TypeError): agent = None
            if not agent: return [f"Agent {agent_id_str} not found in your roster."]
            if district_key not in self.districts: return [f"District '{district_key}' does not exist."]
            agent.location = district_key; return [f"Agent {agent!r} has been deployed to {self.districts[district_key].name}."]
        elif verb == "op" and len(args) >= 3 and args[1] == "on":
            op_name, target_key = args[0], args[2]
            if op_name == "takeover":
                if target_key not in self.districts: return ["Invalid district target."]
                district = self.districts[target_key]
                if district.controller and district.controller in self.alliances[player_id]: return ["You cannot take over an allied district!"]
                execs_here = [a for a in self.agents[player_id] if a.agent_type == 'exec' and a.location == target_key]
                if not execs_here: return ["You need an Exec in the district to attempt a takeover."]
                rival_execs = [a for pid in self.active_players if pid != player_id for a in self.agents[pid] if a.agent_type == 'exec' and a.location == target_key]
                if len(execs_here) > len(rival_execs):
                    district.controller = player_id; return [f"SUCCESS! You have seized control of {district.name}!"]
                else: return [f"FAILURE! Your influence is not strong enough in {district.name}."]
            elif op_name == "datamine":
                if target_key not in self.districts: return ["Invalid district target."]
                district = self.districts[target_key]
                if not district.controller or district.controller == player_id: return ["Cannot perform datamine on an uncontrolled or your own district."]
                if district.controller in self.alliances[player_id]: return ["You cannot steal from an ally!"]
                netrunners_here = [a for a in self.agents[player_id] if a.agent_type == 'netrunner' and a.location == target_key]
                if not netrunners_here: return ["You need a Netrunner in the district for this operation."]
                stolen_creds = random.randint(20, 50); self.creds[district.controller] = max(0, self.creds[district.controller] - stolen_creds)
                self.creds[player_id] += stolen_creds; return [f"SUCCESS! Siphoned {stolen_creds} Creds from Corp {self.player_map[district.controller]}'s accounts!"]
            elif op_name == "sabotage":
                try: target_agent_id = int("".join(filter(str.isdigit, target_key))); target_agent = next((a for pid in self.active_players for a in self.agents[pid] if a.agent_id == target_agent_id), None)
                except (ValueError, TypeError): return ["Invalid target agent ID for sabotage."]
                if not target_agent: return ["Target agent not found."]
                if target_agent.owner_id in self.alliances[player_id]: return ["You cannot sabotage an allied agent!"]
                fixers_here = [a for a in self.agents[player_id] if a.agent_type == 'fixer' and a.location == target_agent.location]
                if not fixers_here: return ["You need a Fixer in the same district for this operation."]
                self.agents[target_agent.owner_id].remove(target_agent); return [f"SUCCESS! {target_agent!r} belonging to Corp {self.player_map[target_agent.owner_id]} has been... removed."]
            return ["Invalid operation."]
        return ["Invalid command syntax."]

    async def run_game(self):
        await self.broadcast(self.get_initial_status())
        while not self.is_game_over():
            player_id = self.turn_manager.current_player_id
            self.creds[player_id] += 20 + 10 * len([d for d in self.districts.values() if d.controller == player_id])
            command_str = ""
            if self.is_single_player and player_id.startswith("Bot_"):
                await asyncio.sleep(1.5); command_str = self._get_bot_action(player_id)
                await self.broadcast(f"Processing directives from CEO {player_id[:6]}...", inverse=True)
            else:
                writer, reader = self.players.get(player_id), self.player_readers.get(player_id)
                if not writer or writer.is_closing():
                    if player_id in self.active_players: self.active_players.remove(player_id)
                    self.turn_manager.next_turn(); continue
                await self._display_text(writer, reader, self.get_status_for_player(player_id))
                prompt = self._format_prompt(f"Directives for CEO {player_id[:6]} > ")
                command_str = await utils.get_input_socket(reader, writer, prompt)
            result_messages = self.process_command(player_id, command_str)
            if result_messages: await self.broadcast("\n".join(result_messages))
            self.turn_manager.next_turn()