# --- File: utils/web_main_menu_mod.py (Updated) ---

import asyncio
from . import manufacturers_mod
from . import bulletin_mod
from . import sysop_mod
from . import games_mod
from . import room_manager
from . import file_mod
from . import message_mod
import json

# --- The BBS Room Map ---
ROOM_MAP = {
    'lobby': {
        'name': 'The Main Lobby',
        'description': 'A bustling main lobby with doors leading to different areas.',
        'exits': {'n': 'bulletins', 'e': 'games', 'w': 'files', 's': 'messages', 'u': 'sysop', 'd': 'logoff'},
        'action': None
    },
    'bulletins': {
        'name': 'System Bulletins',
        'description': 'Official system announcements are posted here.',
        'exits': {'s': 'lobby'},
        'action': bulletin_mod.run_bulletin_menu
    },
    'games': {
        'name': 'The Games Room',
        'description': 'A noisy arcade with classic game machines humming in the corner.',
        'exits': {'w': 'lobby'},
        'action': games_mod.run_games_menu
    },
    'files': {
        'name': 'The File Library',
        'description': 'A massive room filled with digital data tapes. You can access all of the TOSEC file library from here.',
        'exits': {'e': 'lobby'},
        'action': file_mod.run_file_menu
    },
    'messages': {
        'name': 'The Message Board',
        'description': 'The walls are covered with digital bulletin boards from all over the world.',
        'exits': {'n': 'lobby'},
        'action': 'message_manager'
    },
    'sysop': {
        'name': 'Sysop Office',
        'description': 'This is the main control room, filled with blinking lights and whirring fans.',
        'exits': {'d': 'lobby'},
        'action': 'sysop_manager'
    }
}

async def main_menu_loop(player, server_context):
    """The main loop for MUD-style navigation, adapted for web clients."""
    player.current_room = 'lobby'
    message_manager = message_mod.MessageManager(server_context['config'].get('DB_FILE'), server_context['PLAYERS'])
    
    while True:
        room_data = ROOM_MAP.get(player.current_room)
        if not room_data:
            player.current_room = 'lobby'
            room_data = ROOM_MAP['lobby']

        # Clear screen and display room information
        await player.output_adapter.send_line("clear")
        await player.output_adapter.send_line(f"\r\n--- {room_data['name']} ---")
        await player.output_adapter.send_line(f"\r\n{room_data['description']}")
        
        # Send the exits to the client for rendering as clickable links
        await player.output_adapter.send_exits(room_data['exits'])
        
        # The client will now display a prompt and wait for a click or keyboard command.
        user_input = await player.output_adapter.get_input("\r\n> ")
        
        # Handle commands, including JSON commands from mouse clicks
        try:
            command = json.loads(user_input)
            if command.get('action') == 'move':
                await player.bbs_session.handle_navigation(command.get('direction'))
                continue
        except (json.JSONDecodeError, TypeError):
            # It's a regular text command
            pass

        command = user_input.lower().split()
        if not command:
            continue

        verb = command[0]

        if verb in ['go', 'g']:
            if len(command) > 1 and command[1] in room_data['exits']:
                player.current_room = room_data['exits'][command[1]]
            else:
                await player.output_adapter.send_line("\r\nInvalid direction. Please try again.")
        elif verb in room_data['exits']:
            player.current_room = room_data['exits'][verb]
        elif verb == 'sysop':
            if player.access_level >= 100 and room_data['action'] == 'sysop_manager':
                await sysop_mod.run_menu(player, server_context)
            else:
                await player.output_adapter.send_line("\r\nAccess Denied.")
        # Handle other room actions
        elif verb in ['files', 'bulletins', 'games', 'messages']:
            if room_data['action'] == 'message_manager':
                await message_mod.run_message_menu(player)
            elif room_data['action'] and callable(room_data['action']):
                await room_data['action'](player)
        else:
            await player.output_adapter.send_line("\r\nInvalid command. Please try again.")