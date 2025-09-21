# C:\Getro_Me_Some_Retro_Arcade\utils\bbs_handler.py

# --- Relative imports since this module is inside the 'utils' package ---
from .player import Player
from . import config_loader, log_utils, manufacturers_mod, file_mod, message_mod
from . import general_translator_mod as translator
from .login_mod import LoginManager
from .mainmenu_mod import prompt_for_command
from .sysop_mod import SysOpManager
from .connection_manager import check_and_ban_ip
from .output_adapters import TelnetOutputAdapter

async def handle_bbs_connection(reader, writer, server_state):
    """
    Handles a single incoming BBS connection session.
    The login process is now fully embedded within this handler.
    """
    addr = writer.get_extra_info('peername')
    
    # Check for excessive connections before creating a session
    is_ok, reason = check_and_ban_ip(addr[0])
    if not is_ok:
        log_utils.log_session_info(f"Connection from {addr} rejected: {reason}")
        writer.close()
        await writer.wait_closed()
        return

    log_utils.log_session_info(f"New connection from {addr}")
    
    # Perform Telnet negotiation (as previously defined)
    try:
        first_byte = await reader.read(1)
        if not first_byte: writer.close(); return
        if first_byte[0] != 0xff:
            writer.write(first_byte)
            await writer.drain()
    except Exception as e:
        log_utils.log_session_info(f"Telnet negotiation error with {addr}: {e}")
        writer.close(); await writer.wait_closed(); return

    # Use a temporary output adapter for the login process
    temp_player = Player(reader, writer)
    output_adapter = TelnetOutputAdapter(reader, writer, temp_player)
    
    login_manager = LoginManager(config_loader.CONFIG['DB_FILE'], server_state['PLAYERS'])
    
    try:
        # Pass the adapter to the login manager to handle all I/O
        player = await login_manager.handle_login_and_registration(output_adapter)
        
        if player:
            player.reader = reader
            player.writer = writer
            player.addr = addr
            server_state['PLAYERS'][player.uid] = player
            
            # Now that we have a logged-in player, set the correct character set
            player.char_to_code, player.code_to_char = manufacturers_mod.load_character_set(
                player.manufacturer, player.platform
            )
            
            log_utils.log_session_info(f"User '{player.username}' logged in from {addr}")
            
            server_context = {
                'players': server_state['PLAYERS'],
                'challenges': server_state['CHALLENGES'],
                'launch_game': None, # Placeholder
                'find_player': lambda name: next((p for p in server_state['PLAYERS'].values() if p.username.lower() == name.lower()), None),
                'sysop_manager': SysOpManager(server_state['PLAYERS'], server_state['SERVER_START_TIME'], None, config_loader.CONFIG['DB_FILE']),
                'db_file': config_loader.CONFIG['DB_FILE'],
                'file_dir': config_loader.CONFIG['FILE_DIR']
            }
            
            # Initialize other modules after a successful login
            file_mod.init_file_mod(server_context['db_file'], server_context['file_dir'])
            message_mod.init_message_mod(server_context['db_file'])
            
            await translator.bbs_print(player, f"\r\nWelcome, {player.username}! Enjoy your visit to SpyNet.", 0)
            await prompt_for_command(player, server_context)
        else:
            await translator.bbs_print(temp_player, "\r\nLogin failed. Disconnecting.", 0)
            log_utils.log_session_info(f"Login failed for connection from {addr}")
            
    except Exception as e:
        log_utils.log_session_info(f"An error occurred with {addr}: {e}")
    finally:
        # Ensure the connection is closed and the player is removed from state
        if 'player' in locals() and player and player.uid in server_state['PLAYERS']:
            del server_state['PLAYERS'][player.uid]
        log_utils.log_session_info(f"Closing connection from {addr}")
        writer.close()
        await writer.wait_closed()