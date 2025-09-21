# --- File: utils/bulletin_mod.py (FIXED) ---
from . import general_translator_mod as utils
from . import log_utils

# The content for the BBS bulletins is stored directly in this list.
# You can add more dictionaries to this list to create new bulletins.
BULLETINS = [
    {
        "title": "Welcome to the ATASCII Arcade!",
        "content": [
            "Welcome to the system!",
            "This BBS is a tribute to the dial-up days of the 80s.",
            "Please be respectful to other users and have fun.",
            "",
            " - The SysOp"
        ]
    },
    {
        "title": "System News (2025-09-15)",
        "content": [
            "All nine multiplayer and single-player games are now online!",
            "Challenge other users from the Games menu or by using the",
            "'challenge' command directly from the main menu.",
            "Report any bugs to the SysOp via the message system."
        ]
    }
]

# A constant for a standardized wait time, replacing a "magic number".
PAUSE_DURATION = 1.5

async def run_bulletin_menu(player):
    """Displays the list of bulletins and allows the user to read them."""
    while True:
        await utils.bbs_print(player.reader, player.writer, utils.CLEAR_SCREEN, player.session_speed)
        
        # Fixed the TypeError by removing the unsupported 'inverse' parameter
        await utils.bbs_print(player.reader, player.writer, "--- System Bulletins ---", player.session_speed)
        
        for i, bulletin in enumerate(BULLETINS, 1):
            await utils.bbs_print(player.reader, player.writer, f"({i}) {bulletin['title']}", player.session_speed)
        
        await utils.bbs_print(player.reader, player.writer, "", player.session_speed)
        choice_str = await utils.prompt_for_input(player.reader, player.writer, "Enter # to read, or (Q)uit: ", player.session_speed)

        if not choice_str:
            # Handle empty input on disconnect
            break

        choice_str = choice_str.lower()
        
        if choice_str == 'q':
            break

        if choice_str.isdigit():
            try:
                choice_num = int(choice_str)
                if 1 <= choice_num <= len(BULLETINS):
                    bulletin = BULLETINS[choice_num - 1]
                    
                    await utils.bbs_print(player.reader, player.writer, utils.CLEAR_SCREEN, player.session_speed)
                    
                    # Fixed the TypeError by removing the unsupported 'inverse' parameter
                    await utils.bbs_print(player.reader, player.writer, f"--- {bulletin['title']} ---", player.session_speed)
                    for line in bulletin['content']:
                        await utils.bbs_print(player.reader, player.writer, line, player.session_speed)
                    
                    await utils.prompt_for_enter(player.reader, player.writer, player.session_speed)
                else:
                    await display_error_and_pause(player, "Invalid bulletin number. Please try again.")
            except ValueError:
                await display_error_and_pause(player, "Invalid input. Please enter a number or 'Q'.")
        else:
            await display_error_and_pause(player, "Invalid command. Please enter a number or 'Q'.")

async def display_error_and_pause(player, message):
    """
    A helper function to display an error message and pause.
    This consolidates repetitive code for better maintainability.
    """
    await utils.bbs_print(player.reader, player.writer, message, player.session_speed)
    await utils.wait(PAUSE_DURATION)