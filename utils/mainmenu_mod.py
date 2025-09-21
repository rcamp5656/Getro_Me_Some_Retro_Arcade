# C:\Getro_Me_Some_Retro_Arcade\utils\mainmenu_mod.py

import asyncio
from . import general_translator_mod as translator
from . import log_utils
from .file_mod import run_file_menu
from .bulletin_mod import run_bulletin_menu
from .games_mod import run_games_menu
from .message_mod import MessageManager
from .sysop_mod import SysOpManager

# --- The BBS Map ---
ROOM_MAP = {
    'hub': {
        'name': 'The Main Hub',
        'description': 'You are in the central hub of the BBS. A warm glow fills the room. Main menus are to the north, east, west, and south.',
        'exits': {'n': 'bulletins', 'e': 'messages', 's': 'sysop', 'w': 'games', 'u': 'files', 'd': 'logoff'},
        'action': None
    },
    'files': {
        'name': 'The File Library',
        'description': 'A massive room filled with digital data tapes. You can access all of the TOSEC file library from here.',
        'exits': {'d': 'hub'},
        'action': run_file_menu
    },
    'messages': {
        'name': 'The Message Board',
        'description': 'The walls are covered with digital bulletin boards from all over the world.',
        'exits': {'w': 'hub'},
        'action': 'message_manager'
    },
    'sysop': {
        'name': 'Sysop Office',
        'description': 'This is the main control room, filled with blinking lights and whirring fans.',
        'exits': {'n': 'hub'},
        'action': 'sysop_manager'
    },
    'games': {
        'name': 'The Games Room',
        'description': 'A noisy arcade with classic game machines humming in the corner.',
        'exits': {'e': 'hub'},
        'action': run_games_menu
    },
    'bulletins': {
        'name': 'System Bulletins',
        'description': 'Official system announcements are posted here.',
        'exits': {'s': 'hub'},
        'action': run_bulletin_menu
    }
}

async def main_menu_loop(player, server_context):
    """The main loop for MUD-style navigation."""
    player.current_room = 'hub'
    
    message_manager = MessageManager(server_context['db_file'], server_context['players'], server_context['find_player'])
    sysop_manager = server_context['sysop_manager']
    
    while True:
        room_data = ROOM_MAP[player.current_room]
        
        await translator.bbs_print(player, translator.CLEAR_SCREEN, 0)
        
        await translator.bbs_print(player, f"\r\n--- {room_data['name']} ---", 0)
        await translator.bbs_print(player, f"\r\n{room_data['description']}", 0)
        
        exits_text = ", ".join(f"Go {direction.upper()}" for direction in room_data['exits'].keys())
        await translator.bbs_print(player, f"\r\nExits: {exits_text}", 0)
        
        if room_data['action'] == run_file_menu:
            await translator.bbs_print(player, "Type 'files' to interact with this room.", 0)
        elif room_data['action'] == run_bulletin_mod.run_bulletin_menu:
            await translator.bbs_print(player, "Type 'bulletins' to interact with this room.", 0)
        elif room_data['action'] == run_games_mod.run_games_menu:
            await translator.bbs_print(player, "Type 'games' to interact with this room.", 0)
        elif room_data['action'] == 'message_manager':
            await translator.bbs_print(player, "Type 'messages' to interact with this room.", 0)
        elif room_data['action'] == 'sysop_manager':
            if player.access_level >= 100:
                await translator.bbs_print(player, "Type 'sysop' to interact with this room.", 0)
            else:
                pass

        user_input = await translator.read_line(player, "\r\n> ")
        
        if user_input is None or user_input.lower() in ['quit', 'logoff', 'goodbye']:
            break

        command = user_input.lower().split()
        
        if not command:
            continue

        if command[0] in ['go', 'g']:
            if len(command) > 1 and command[1] in room_data['exits']:
                player.current_room = room_data['exits'][command[1]]
            else:
                await translator.bbs_print(player, "\r\nInvalid direction. Please try again.", 0)
        elif command[0] in room_data['exits']:
            player.current_room = room_data['exits'][command[0]]
        elif command[0] == '.speed':
            if player.session_speed == 0.01:
                player.session_speed = 0.033
                await translator.bbs_print(player, "\r\n--> 300 Baud Simulation: ACTIVATED", 0)
            else:
                player.session_speed = 0.01
                await translator.bbs_print(player, "\r\n--> Normal Speed: RESTORED", 0)
        elif command[0] == 'files' and room_data['action'] == run_file_menu:
            await run_file_menu(player)
        elif command[0] == 'bulletins' and room_data['action'] == run_bulletin_menu:
            await run_bulletin_menu(player)
        elif command[0] == 'games' and room_data['action'] == run_games_menu:
            await run_games_menu(player, server_context)
        elif command[0] == 'messages' and room_data['action'] == 'message_manager':
            await message_manager.run_message_menu(player)
        elif command[0] == 'sysop' and player.access_level >= 100:
            await sysop_manager.run_menu(player)
        elif command[0] == 'sysop' and player.access_level < 100:
            await translator.bbs_print(player, "\r\nAccess Denied.", 0)
        else:
            await translator.bbs_print(player, "\r\nInvalid command. Please try again.", 0)


async def prompt_for_command(player, server_context):
    """The entry point from server.py, which starts the main menu loop."""
    await main_menu_loop(player, server_context)