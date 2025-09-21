# --- File: doors/text_adventure_mod.py ---
import asyncio
import textwrap
from utils import atascii_mod as utils

class GameState:
    """Manages the single-player text adventure game."""
    def __init__(self, players, player_readers):
        # This is a single-player game, so we only care about the first player.
        self.player_id = players.keys()[0] if isinstance(players, dict) else players[0]
        self.writer = player_readers[self.player_id]['writer'] if isinstance(players, dict) else players[0].writer
        self.reader = player_readers[self.player_id]['reader'] if isinstance(players, dict) else players[0].reader

        self.game_over = False
        self.game_over_message = ""
        
        # --- Player and World State ---
        self.player_location = "outside"
        self.player_inventory = []
        self.game_flags = {
            "torch_lit": False,
            "chest_open": False
        }
        self._initialize_world()

    def _initialize_world(self):
        """Defines the game map, items, and objects."""
        self.world = {
            "outside": {
                "desc": "You are standing at the entrance to a dark cave on a mountainside. A cool breeze blows through the tall pines. The only obvious exit is into the [cave].",
                "exits": {"cave": "entrance", "north": "outside", "in": "entrance"},
                "items": ["a handful of [pine] needles"],
                "objects": {
                    "cave": "It is a dark and foreboding maw in the side of the mountain. You cannot see anything inside.",
                    "pines": "They are tall and ancient, their needles carpeting the ground."
                }
            },
            "entrance": {
                "desc": "You are in the entrance of the cave. It is dark and damp. You can hear the dripping of water echoing from deeper within. A narrow passage leads further [in]. The way [out] is behind you.",
                "exits": {"in": "main_cavern", "deeper": "main_cavern", "out": "outside"},
                "items": ["an unlit [torch]"],
                "objects": {
                    "walls": "The cave walls are slick with moisture.",
                    "passage": "It is a tight squeeze, leading into the darkness."
                }
            },
            "main_cavern": {
                "desc": "You are in a large, main cavern. The sound of dripping water is louder here. To the [north], a passage is blocked by a heavy wooden [door]. Another passage leads back to the [entrance].",
                "exits": {"entrance": "entrance"},
                "items": ["a rusty [crowbar]"],
                "objects": {
                    "door": "It's a heavy oak door, banded with iron. It appears to be locked tight.",
                    "ceiling": "You can just barely make out stalactites high above."
                }
            },
            "grotto": {
                "desc": "You have opened the door and entered a small, hidden grotto! In the center of the room, on a stone pedestal, sits a large wooden [chest]. The only way out is back to the [cavern].",
                "exits": {"cavern": "main_cavern"},
                "items": [],
                "objects": {
                    "chest": "A large, iron-bound chest. It's shut tight and looks very sturdy.",
                    "pedestal": "A simple stone pedestal, clearly meant to display something important."
                }
            }
        }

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
    async def _wait_for_key(self, page_num, total_pages):
        await utils.get_input_socket(self.reader, self.writer, f" --- Press Enter for More ({page_num}/{total_pages}) --- ")
    async def _display_text(self, text, inverse=False):
        if self.writer.is_closing(): return
        pages = self._format_and_paginate(text)
        for i, page in enumerate(pages):
            utils.write_line_socket(self.writer, page, inverse)
            if i < len(pages) - 1: await self._wait_for_key(i + 1, len(pages))
    def _format_prompt(self, text):
        if len(text) < 30: return text + chr(155)
        return f" {text.ljust(35)} "

    # --- GAME LOGIC ---
    def is_game_over(self): return self.game_over

    def process_command(self, command_str):
        parts = command_str.lower().split(); verb, target = (parts[0], " ".join(parts[1:])) if parts else ('', '')
        room = self.world[self.player_location]

        if verb in ["n", "s", "e", "w", "north", "south", "east", "west", "in", "out", "deeper"]:
            verb = "go"
            target = parts[0]

        if verb == "go":
            # Dark room check
            if self.player_location in ["main_cavern", "grotto"] and not self.game_flags["torch_lit"]:
                return ["It's pitch black! You stumble around and can't find an exit."]
            
            if target in room["exits"]:
                self.player_location = room["exits"][target]
                return [self.do_look()]
            return ["You can't go that way."]

        if verb in ["look", "l"]:
            return [self.do_look()]

        if verb in ["get", "take"]:
            # Reformat target to match item format, e.g., "torch" -> "[torch]"
            item_to_get = f"[{target}]"
            if item_to_get in room["items"]:
                self.player_inventory.append(item_to_get)
                room["items"].remove(item_to_get)
                return [f"You take the {target}."]
            return [f"You don't see a {target} here."]

        if verb in ["inventory", "i"]:
            if not self.player_inventory: return ["You are not carrying anything."]
            return ["You are carrying: " + ", ".join(self.player_inventory)]

        if verb in ["examine", "x"]:
            item_to_examine = f"[{target}]"
            if item_to_examine in self.player_inventory or item_to_examine in room["items"]:
                # This could be expanded with more detailed descriptions
                return [f"It's a perfectly normal {target}."]
            if target in room["objects"]:
                return [room["objects"][target]]
            return [f"You don't see a {target} to examine."]

        if verb == "use":
            parts = target.split(" on ")
            if len(parts) != 2: return ["What do you want to use on what? (e.g., use crowbar on chest)"]
            item, obj = f"[{parts[0]}]", parts[1]

            if item not in self.player_inventory: return [f"You don't have a {parts[0]}."]
            
            if item == "[unlit torch]":
                self.game_flags["torch_lit"] = True
                self.player_inventory.remove("[unlit torch]")
                self.player_inventory.append("[lit torch]")
                return ["You strike a match and light the torch. The cave is now illuminated!"]
            
            if item == "[crowbar]" and obj == "door" and self.player_location == "main_cavern":
                self.world["main_cavern"]["exits"]["north"] = "grotto"
                return ["With a mighty heave, you wedge the crowbar into the door frame and pry it open with a loud *CRACK*!"]
            
            if item == "[crowbar]" and obj == "chest" and self.player_location == "grotto":
                if self.game_flags["chest_open"]: return ["The chest is already open."]
                self.game_flags["chest_open"] = True
                self.world["grotto"]["items"].append("the [Amulet] of ATASCII")
                return ["You force the crowbar under the lid of the chest and wrench it open! Inside, you see a glittering amulet!"]

        return ["I don't understand that command."]

    def do_look(self):
        """Generates the description for the current room."""
        room = self.world[self.player_location]
        
        # Dark room check
        if self.player_location in ["main_cavern", "grotto"] and not self.game_flags["torch_lit"]:
            return "It is pitch black. You are likely to be eaten by a grue."

        description = room["desc"]
        if room["items"]:
            description += "\nYou see: " + ", ".join(room["items"]) + "."
        return description

    async def run_game(self):
        await self._display_text("You stand before a dark cave, a sense of adventure stirring within you...", inverse=True)
        await asyncio.sleep(2)

        while not self.is_game_over():
            if self.writer.is_closing(): break
            
            # Every turn starts with describing the surroundings
            await self._display_text(self.do_look())
            
            prompt = self._format_prompt(" > ")
            command_str = await utils.get_input_socket(self.reader, self.writer, prompt)
            
            if not command_str: continue
            
            result_messages = self.process_command(command_str)
            await self._display_text("\n".join(result_messages))

            # Check for win condition
            if "[Amulet] of ATASCII" in self.player_inventory:
                self.game_over = True
                self.game_over_message = "You have found the Amulet of ATASCII! You are a true adventurer! Congratulations!"