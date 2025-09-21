# --- File: doors/derelict_mod.py (Electric Boogaloo: The Lost Tapes) ---
import asyncio
import random
import textwrap
from utils import atascii_mod as utils

class TurnManager:
    """Manages the turn order for the 2 players."""
    def __init__(self, player_ids, max_turns=60):
        self.player_ids = list(player_ids)
        self.current_turn_index = 0
        self.current_player_id = self.player_ids[0] if self.player_ids else None
        self.turns_left = max_turns

    def next_turn(self):
        if not self.player_ids: return
        self.current_turn_index = (self.current_turn_index + 1) % len(self.player_ids)
        self.current_player_id = self.player_ids[self.current_turn_index]
        if self.current_turn_index == 0: self.turns_left -= 1

class GameState:
    """Manages the entire co-op puzzle adventure."""
    def __init__(self, players, player_readers):
        self.players, self.player_readers = players, player_readers
        self.active_players = list(players.keys())
        self.is_single_player = len(self.active_players) == 1
        
        if self.is_single_player:
            self.p1_id = self.active_players[0]
            self.p2_id = "p2_phantom"
            # In SP, player controls both, so no turns. We just count down.
            self.turns_left = 80
            self.turn_manager = None 
            self.player_ids_for_state = [self.p1_id, self.p2_id]
        else:
            self.turn_manager = TurnManager(self.active_players)
            self.player_ids_for_state = self.active_players

        self.player_locations = {pid: "Lobby" for pid in self.player_ids_for_state}
        self.player_inventories = {pid: [] for pid in self.player_ids_for_state}
        self.pending_sync_action = {"player_id": None, "action": None, "location": None}
        self.ai_event_cooldown = 4
        self.quest_flags = {
            "power_on": False, "lounge_unlocked": False, "found_drum_tape": False,
            "found_bass_tape": False, "found_synth_tape": False, "master_tape_mixed": False,
            "escape_door_open": False
        }
        self.game_over_message = ""
        self._initialize_studio()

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

    def _initialize_studio(self):
        self.studio_map = {
            "Lobby": {"desc": "A slick lobby with chrome furniture and posters. The main door is locked tight. A door leads [east] to a hallway.", "exits": {"east": "Hallway"}, "items": ["[Note]", "[Dead Flashlight]"], "objects": {"door": "A heavy steel door with no handle. A digital lock glows next to it.", "posters": "Posters for bands like 'The System' and 'Kraftwerk'."}},
            "Hallway": {"desc": "A long hallway with pulsing neon stripes. Doors lead [west] to the Lobby, [north] to the Control Room, and [south] to the Lounge.", "exits": {"west": "Lobby", "north": "Control Room", "south": "Lounge"}, "items": [], "objects": {"lounge door": "A stylish door with 'LOUNGE' written in pink neon. It's locked with a keypad."}},
            "Control Room": {"desc": "A room with mixing boards and glowing buttons. A large window looks to the Main Stage. A door leads [south] to the Hallway.", "exits": {"south": "Hallway", "east": "Main Stage"}, "items": [], "objects": {"mixing board": "A massive board with three empty tape slots labelled DRUM, BASS, and SYNTH.", "window": "You can see the dark, empty Main Stage.", "power panel": "A panel with a single, large, tempting red button. It's unlit."}},
            "Main Stage": {"desc": "A huge, dark stage. Scaffolding and cables are everywhere. The only exit is [west] back to the Control Room.", "exits": {"west": "Control Room"}, "items": [], "objects": {"scaffolding": "A tangle of metal beams. You can't see the top in the darkness."}},
            "Lounge": {"desc": "A trashed lounge with overturned couches. An old arcade machine is in the corner. Exits lead [north] and [east].", "exits": {"north": "Hallway", "east": "Recording Booth"}, "items": ["[Fuse]", "[Batteries]"], "objects": {"arcade machine": "An old 'Donkey Kong' machine. It's unplugged."}},
            "Recording Booth": {"desc": "A sound-proofed room with a microphone stand. A door leads [west] to the Lounge.", "exits": {"west": "Lounge"}, "items": [], "objects": {"microphone": "A classic silver microphone. It's connected to a dead console.", "synth": "A huge 'SynthMaster 5000' sits here. A small panel on it is open, revealing a missing fuse."}},
            "Broadcast Booth": {"desc": "The highest room in the studio. A large tape deck labelled 'MASTER BROADCAST' is here. This is it!", "exits": {"south": "Control Room"}, "items": [], "objects": {"tape deck": "The final console. This is where the Master Tape goes."}}
        }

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
        return "The studio door slams shut! [BALL]\nA distorted voice from the speakers crackles: 'The show must go on... forever!'"

    def is_game_over(self):
        if self.quest_flags["escape_door_open"]:
            self.game_over_message = "You've overridden the AI! The main doors hiss open! You're free! [HEART]"
            return True
        turns = self.turns_left if self.is_single_player else self.turn_manager.turns_left
        if turns <= 0:
            self.game_over_message = "The studio's power grid overloads! You are trapped in the video forever."
            return True
        return False

    def get_status_for_player(self, player_id):
        if self.is_single_player:
            status = f"\n--- STUDIO STATUS --- ({int(self.turns_left)} turns left)\n"
            for pid, name in [(self.p1_id, "P1"), (self.p2_id, "P2")]:
                loc_key = self.player_locations[pid]
                inv_str = ", ".join(self.player_inventories[pid]) or 'empty'
                status += f" {name} Location: {loc_key}\n"
                status += f" {name} Inventory: {inv_str}\n"
            p1_room = self.studio_map[self.player_locations[self.p1_id]]
            status += f"\nCurrent Room ({self.player_locations[self.p1_id]}):\n"
            status += f"{p1_room['desc']}\n"
            if p1_room['items']: status += f"You see: {', '.join(p1_room['items'])}\n"
            status += "Commands: p1 <cmd>, p2 <cmd> (e.g. p1 go east)"
            return status

        location_key = self.player_locations[player_id]; room = self.studio_map[location_key]
        other_pid = next((p for p in self.active_players if p != player_id), None)
        status = f"\n--- {location_key} --- ({int(self.turn_manager.turns_left)} turns left)\n{room['desc']}\n"
        if other_pid and self.player_locations.get(other_pid) == location_key: status += f"Your partner is here with you.\n"
        elif other_pid: status += f"Your partner is in the {self.player_locations.get(other_pid)}.\n"
        status += f"Exits are: {', '.join(room['exits'].keys())}\n"
        if room['items']: status += f"You see: {', '.join(room['items'])}\n"
        status += f"Your inventory: {', '.join(self.player_inventories[player_id]) if self.player_inventories[player_id] else 'empty'}"
        return status
        
    async def check_for_ai_events(self):
        self.ai_event_cooldown -= 1
        if self.ai_event_cooldown <= 0:
            self.ai_event_cooldown = random.randint(3, 5)
            events = ["A burst of static screeches: 'Your rhythm is weak!'", "The lights flicker violently.", "A distorted voice whispers: 'You can't escape the beat...'"]
            await self.broadcast(f"\n[MAXI-BEAT] {random.choice(events)}", inverse=True)

    def process_command(self, player_id, command_str):
        if self.is_single_player:
            parts = command_str.lower().split()
            if not parts or parts[0] not in ['p1', 'p2']:
                return ["You must specify which person to command: 'p1 <cmd>' or 'p2 <cmd>'."]
            target_pid = self.p1_id if parts[0] == 'p1' else self.p2_id
            command_str = " ".join(parts[1:])
        else:
            target_pid = player_id
        
        parts = command_str.lower().split(); verb, args = (parts[0], parts[1:]) if parts else ('', [])
        location = self.player_locations[target_pid]; inventory = self.player_inventories[target_pid]
        
        display_name = "P1" if target_pid == self.p1_id else "P2"
        if not self.is_single_player: display_name = target_pid[:6]

        if verb in ["go", "move"] and args:
            if args[0] in self.studio_map[location]["exits"]:
                new_location = self.studio_map[location]["exits"][args[0]]
                if location == "Hallway" and new_location == "Lounge" and not self.quest_flags['lounge_unlocked']:
                    return ["The door to the Lounge is locked by a keypad."]
                self.player_locations[target_pid] = new_location
                return [f"{display_name} moves to the {new_location}."]
            return ["You can't go that way."]
        
        if verb in ["get", "take"]:
            item_name = f"[{' '.join(args).capitalize()}]"
            if item_name in self.studio_map[location]["items"]:
                self.studio_map[location]["items"].remove(item_name); inventory.append(item_name)
                if item_name == '[Drum Tape]': self.quest_flags['found_drum_tape'] = True
                if item_name == '[Bassline Tape]': self.quest_flags['found_bass_tape'] = True
                if item_name == '[Synth Lead]': self.quest_flags['found_synth_tape'] = True
                return [f"{display_name} picks up the {item_name}."]
            return [f"There is no '{' '.join(args)}' here."]
            
        if verb in ["inventory", "i"]: return [f"Carrying: {', '.join(inventory) if inventory else 'nothing'}."]
        if verb == "look" and args and args[0] == "at":
            obj_name = " ".join(args[1:])
            if obj_name in self.studio_map[location]["objects"]: return [self.studio_map[location]["objects"][obj_name]]
            item_name = f"[{obj_name.capitalize()}]"
            if item_name in inventory and item_name == "[Note]": return ["The note reads: 'The lounge code is the year the TR-808 was released!'"]
            return [f"You don't see a '{obj_name}' here."]

        if verb == "combine" and "with" in args:
            with_idx = args.index("with"); item1_str, item2_str = " ".join(args[:with_idx]), " ".join(args[with_idx+1:])
            item1_name, item2_name = f"[{item1_str.capitalize()}]", f"[{item2_str.capitalize()}]"
            if item1_name in inventory and item2_name in inventory:
                if {item1_name, item2_name} == {"[Dead Flashlight]", "[Batteries]"}:
                    inventory.remove("[Dead Flashlight]"); inventory.remove("[Batteries]"); inventory.append("[Working Flashlight]")
                    return ["You put the batteries in the flashlight. It works!"]
                return ["You can't combine those items."]
            return ["You don't have both items."]

        if verb == "keypad" and args:
            if location == "Hallway":
                if args[0] == "1980":
                    if self.quest_flags['lounge_unlocked']: return ["The door is already unlocked."]
                    self.quest_flags['lounge_unlocked'] = True; self.studio_map['Lounge']['items'].append('[Drum Tape]')
                    return ["BEEP! The keypad flashes green and the Lounge door clicks open!"]
                return ["BZZT! Wrong code!"]
            return ["There's no keypad here."]

        if verb == "use" and "on" in args:
            on_idx = args.index("on"); item_str, obj_name = " ".join(args[:on_idx]), " ".join(args[on_idx+1:])
            item_name = f"[{item_str.capitalize()}]"
            if item_name not in inventory: return [f"You don't have a {item_name}."]
            if obj_name not in self.studio_map[location]["objects"]: return [f"There is no '{obj_name}' to use that on."]
            if item_name == '[Working Flashlight]' and obj_name == 'scaffolding' and location == 'Main Stage':
                if self.quest_flags['power_on'] and not self.quest_flags['found_bass_tape']:
                    self.studio_map['Main Stage']['items'].append('[Bassline Tape]')
                    return ["You shine the light up into the scaffolding and spot the [Bassline Tape]!"]
                return ["You shine the light around but see nothing else of interest."]
            if item_name == '[Fuse]' and obj_name == 'synth' and location == 'Recording Booth':
                inventory.remove('[Fuse]'); self.studio_map['Recording Booth']['items'].append('[Synth Lead]')
                return ["You plug the fuse into the SynthMaster 5000. It powers up and dispenses the [Synth Lead] tape!"]
            if item_name == '[Master Tape]' and obj_name == 'tape deck' and location == 'Broadcast Booth':
                self.quest_flags["escape_door_open"] = True
                return ["You slam the Master Tape into the deck. The speakers blast an unbelievably funky beat! MAXI-BEAT screams 'NOOOO!' as the system overloads. You hear a loud CLICK from the Lobby..."]
            return [f"Nothing happens."]
        
        if verb == "sync" and args:
            action = args[0]
            if self.is_single_player:
                p1_loc, p2_loc = self.player_locations[self.p1_id], self.player_locations[self.p2_id]
                if {p1_loc, p2_loc} == {'Control Room', 'Recording Booth'}:
                    if self.quest_flags['power_on']: return ["The power is already on!"]
                    self.quest_flags['power_on'] = True; self.studio_map['Control Room']['objects']['power panel'] += " It is now lit."
                    return ["BZZZZT! You coordinate with yourself! The main power grid roars to life!"]
                return ["Your characters aren't in the right positions to sync for that action."]

            other_pid = next((p for p in self.active_players if p != target_pid), None)
            if not other_pid: return ["You need a partner to sync with."]
            if self.pending_sync_action["player_id"] == other_pid:
                p1 = self.pending_sync_action; p2 = {"player_id": target_pid, "action": action, "location": location}
                self.pending_sync_action = {"player_id": None}
                if {p1['action'], p2['action']} == {'button', 'console'} and {p1['location'], p2['location']} == {'Control Room', 'Recording Booth'}:
                    if self.quest_flags['power_on']: return ["The power is already on!"]
                    self.quest_flags['power_on'] = True; self.studio_map['Control Room']['objects']['power panel'] += " It is now lit."
                    return ["BZZZZT! You sync up! The main power grid roars to life!"]
                if {p1['action'], p2['action']} == {'mix', 'record'} and p1['location'] == 'Control Room' and p2['location'] == 'Control Room':
                    if self.quest_flags['master_tape_mixed']: return ["You've already mixed the tape."]
                    if all(self.quest_flags[f] for f in ['found_drum_tape', 'found_bass_tape', 'found_synth_tape']):
                        self.quest_flags['master_tape_mixed'] = True; self.player_inventories[p1['player_id']].append('[Master Tape]')
                        self.studio_map['Control Room']['exits']['north'] = 'Broadcast Booth'
                        return ["The mixing board whirs! The tapes spin in unison, creating the perfect beat! The [Master Tape] is created!"]
                    return ["You need all three Demo Tapes to create the Master."]
                return ["Your timing is off! Sync failed."]
            else:
                self.pending_sync_action = {"player_id": target_pid, "action": action, "location": location}
                return [f"{display_name} gets ready to `{action}`... waiting for their partner to sync up..."]
        return ["That command is wack."]

    async def run_game(self):
        await self.broadcast(self.get_initial_status())
        
        if self.is_single_player:
            player_id = self.active_players[0]
            writer, reader = self.players.get(player_id), self.player_readers.get(player_id)
            while not self.is_game_over():
                if self.turns_left % 4 == 0: await self.check_for_ai_events()
                if self.is_game_over(): break
                if not writer or writer.is_closing(): self.turns_left = 0; self.game_over_message = "Disconnected."; break

                await self._display_text(writer, reader, self.get_status_for_player(player_id))
                prompt = self._format_prompt(f"Action (e.g. p1 go east) > ")
                command_str = await utils.get_input_socket(reader, writer, prompt)
                result_messages = self.process_command(player_id, command_str)
                await self.broadcast("\n".join(result_messages))
                self.turns_left -= 1
        else:
            while not self.is_game_over():
                if self.turn_manager.current_turn_index == 0: await self.check_for_ai_events()
                if self.is_game_over(): break
                player_id = self.turn_manager.current_player_id
                writer, reader = self.players.get(player_id), self.player_readers.get(player_id)
                if not writer or writer.is_closing():
                    self.turn_manager.turns_left = 0
                    self.game_over_message = f"{player_id[:6]} has disconnected. The mission is a failure."
                    await self.broadcast(self.game_over_message, inverse=True)
                    continue
                
                await self._display_text(writer, reader, self.get_status_for_player(player_id))
                prompt = self._format_prompt(f"Action for {player_id[:6]} > ")
                command_str = await utils.get_input_socket(reader, writer, prompt)
                result_messages = self.process_command(player_id, command_str)
                await self.broadcast("\n".join(result_messages))
                self.turn_manager.next_turn()