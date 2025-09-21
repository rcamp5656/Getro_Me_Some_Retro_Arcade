# --- File: utils/games_mod.py ---
import asyncio
import uuid
from . import general_translator_mod as translator
from . import games_config # CORRECTED: Changed 'config' to 'games_config'
from . import log_utils

# Constants to replace magic numbers
SHORT_WAIT = 1.5
MEDIUM_WAIT = 2

async def launch_game_instance(game_key, players):
    """This function would launch a game instance for the given players."""
    for player in players:
        await translator.bbs_print(player, f"\r\n[GAME] Launching {game_key}...", 0)
    log_utils.log_message(f"GAME: Launching {game_key} for players: {[p.username for p in players]}")


async def run_games_menu(player, server_context):
    """Main loop for the interactive games menu."""
    while True:
        await translator.bbs_print(player, translator.CLEAR_SCREEN, 0)
        await translator.bbs_print(player, "  [BALL]    AVAILABLE GAMES    [BALL]  ", 0)
        await translator.bbs_print(player, " ------------------------------------ ", 0)
        
        game_keys = [game['key'] for game in games_config.GAMES_CONFIG]
        
        for i, game_config in enumerate(games_config.GAMES_CONFIG, 1):
            await translator.bbs_print(player, f"  ({i}) {game_config['name']} ({game_config['players_needed']}P)", 0)

        await translator.bbs_print(player, " ------------------------------------ ", 0)
        await translator.bbs_print(player, "  Enter # to view details & play.", 0)
        await translator.bbs_print(player, "  (Q)uit to Main Menu", 0)
        
        choice_str = await translator.read_line(player, f"\r[{player.username} games] > ")

        if not choice_str or choice_str.lower() == 'q':
            break
        
        if choice_str.isdigit():
            try:
                choice_num = int(choice_str)
                if 1 <= choice_num <= len(game_keys):
                    game_key = game_keys[choice_num - 1]
                    game_launched = await show_game_details(player, game_key, games_config.GAMES_CONFIG[choice_num - 1], server_context)
                    if game_launched:
                        break
                else:
                    await display_error_and_pause(player, "Invalid game number. Please try again.")
            except ValueError:
                await display_error_and_pause(player, "Invalid input. Please enter a number or 'Q'.")
        else:
            await display_error_and_pause(player, "Invalid selection. Please enter a number or 'Q'.")

async def show_game_details(player, game_key, config, server_context):
    """Displays game details and now prompts the user to play."""
    await translator.bbs_print(player, translator.CLEAR_SCREEN, 0)
    await translator.bbs_print(player, f"--- {config['name']} ---", 0)
    await translator.bbs_print(player, config['description'], 0)
    await translator.bbs_print(player, f"\rPlayers: {config['players_needed']}", 0)
    await translator.bbs_print(player, "-" * 20, 0)
    
    if config['players_needed'] > 1:
        play_choice = await translator.read_line(player, "\rPlay Single-Player [s] or Multi-Player [m]? [s/m] > ")
        play_choice = play_choice.lower()
        
        if play_choice == 's':
            await translator.bbs_print(player, f"\rStarting {config['name']}...", 0)
            asyncio.create_task(server_context['launch_game'](game_key, [player]))
            await translator.wait(SHORT_WAIT)
            return True
        elif play_choice == 'm':
            needed = config['players_needed']
            names_str = await translator.read_line(player, f"Who do you want to challenge? (need {needed-1}): ")
            player_names = set(names_str.lower().split())

            if len(player_names) != needed - 1:
                await display_error_and_pause(player, f"Incorrect number of players. This game requires {needed-1} other players.")
                return False
            
            challenged_players = set()
            for name in player_names:
                p_obj = server_context['find_player'](name)
                if not p_obj or p_obj.username.lower() == player.username.lower() or p_obj.status != 'idle':
                    await display_error_and_pause(player, f"Cannot challenge '{name}'. Player not found or is busy.")
                    return False
                challenged_players.add(p_obj)

            if len(challenged_players) == needed - 1:
                challenge_id = str(uuid.uuid4())[:6]
                server_context['challenges'][challenge_id] = {"game_key": game_key, "challenger": player, "challenged": {p.uid for p in challenged_players}, "accepted": set()}
                challenge_msg = f"\r[CHALLENGE] {player.username} has challenged you to '{config['name']}'!\r[CHALLENGE] Type 'accept {challenge_id}' to join."
                for p in challenged_players:
                    await translator.bbs_print(p, challenge_msg, 0)
                await translator.bbs_print(player, f"Challenge issued (ID: {challenge_id})...", 0)
                await translator.wait(MEDIUM_WAIT)
                return True
            else:
                await display_error_and_pause(player, "Challenge failed. Please check player names.")
                return False
        else:
            await display_error_and_pause(player, "Invalid mode selected. Please enter 's' or 'm'.")
            return False

    else:
        play_choice = await translator.read_line(player, "\rPlay now? [y/n] > ")
        if play_choice.lower() == 'y':
            await translator.bbs_print(player, f"\rStarting {config['name']}...", 0)
            asyncio.create_task(server_context['launch_game'](game_key, [player]))
            await translator.wait(SHORT_WAIT)
            return True
        return False
        
async def display_error_and_pause(player, message):
    """
    Helper function to display an error message and pause.
    This consolidates repetitive code for better maintainability.
    """
    await translator.bbs_print(player, message, 0)
    await translator.wait(SHORT_WAIT)