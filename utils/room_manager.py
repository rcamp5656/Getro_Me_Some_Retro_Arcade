# C:\Atari_BBS\utils\room_manager.py
import textwrap
from . import bbs_utils
from . import games_config

def generate_grid_rooms(width, height):
    rooms_dict = {}
    game_list = games_config.GAMES_CONFIG
    if not game_list:
        game_list.append({'key': 'empty', 'name': 'Empty Slot', 'description': 'This room is awaiting a new game installation.'})
    for y in range(height):
        for x in range(width):
            room_id = f"room_{x}_{y}"
            game_index = (y * width + x) % len(game_list)
            game = game_list[game_index]
            exits = {}
            if y > 0: exits["north"] = f"room_{x}_{y-1}"
            if y < height - 1: exits["south"] = f"room_{x}_{y+1}"
            if x > 0: exits["west"] = f"room_{x-1}_{y}"
            if x < width - 1: exits["east"] = f"room_{x+1}_{y}"
            rooms_dict[room_id] = {
                "name": f"{game['name']} (Sector {x}-{y})",
                "desc": game['description'],
                "exits": exits,
                "game_key": game.get('key')
            }
    start_x, start_y = width // 2, height // 2
    start_id = f"room_{start_x}_{start_y}"
    rooms_dict[start_id]["name"] = "The Main Arcade (Central Hub)"
    rooms_dict[start_id]["desc"] = "You are in the central hub of the ATASCII Arcade. Corridors branch off in all directions, leading to different game sectors."
    return rooms_dict

ROOMS = generate_grid_rooms(8, 8)

async def display_room(player):
    if player.room_id not in ROOMS: player.room_id = f"room_{4}_{4}"
    current_room = ROOMS[player.room_id]
    player.writer.write(b'\x1b[2J\x1b[H')
    await player.writer.drain()
    header = f"--- {current_room['name']} ---"
    desc = textwrap.dedent(current_room['desc']).strip()
    exits = "Exits: " + ", ".join(current_room['exits'].keys())
    await bbs_utils.bbs_print(player, header, player.session_speed)
    await bbs_utils.bbs_print(player, desc, player.session_speed)
    await bbs_utils.bbs_print(player, exits, player.session_speed)

async def handle_navigation_command(player, command_parts):
    verb = command_parts[0]
    direction_map = {'n':'north', 's':'south', 'e':'east', 'w':'west', 'north':'north', 'south':'south', 'east':'east', 'west':'west'}
    direction = None
    if verb in direction_map: direction = direction_map[verb]
    elif verb in ['g', 'go'] and len(command_parts) > 1: direction = direction_map.get(command_parts[1])
    if not direction: return False
    current_room = ROOMS[player.room_id]
    if direction in current_room['exits']:
        player.room_id = current_room['exits'][direction]
        await bbs_utils.bbs_print(player, f"\nYou go {direction}...", 0.03)
    else:
        await bbs_utils.bbs_print(player, "You can't go that way.", player.session_speed)
    return True