# --- File: doors/wof_intermission.py ---
import asyncio
import string
import os
from utils import atascii_mod as utils

BAD_WORDS = ["POOP", "FART", "DANG", "HECK", "FOO", "ASS", "BUTT"]
PUZZLE_FILE = "wheel_puzzles.txt"

def _filter_bad_words(text):
    for word in text.upper().split():
        if word in BAD_WORDS: return True
    return False

def _save_puzzle_to_file(puzzle_data):
    try:
        with open(PUZZLE_FILE, 'a') as f:
            f.write(f"{puzzle_data['category']}:{puzzle_data['puzzle']}\n")
    except Exception as e:
        print(f"Error saving puzzle file: {e}")

async def run_intermission(game_state):
    """Allows human players to add new puzzles between games."""
    if game_state.is_single_player: return

    await game_state.broadcast("\n--- INTERMISSION ---", inverse=True)
    
    human_players = [
        (pid, game_state.players[pid], game_state.player_readers[pid])
        for pid in game_state.active_players
        if not pid.startswith("Bot_")
    ]

    for pid, writer, reader in human_players:
        if writer.is_closing(): continue
        
        prompt = game_state._format_prompt("Add a new puzzle to the game? (y/n): ")
        choice = await utils.prompt_for_input(reader, writer, prompt)
        if choice.lower() != 'y': continue

        cat_prompt = game_state._format_prompt("Enter Category (e.g., Phrase): ")
        category = await utils.prompt_for_input(reader, writer, cat_prompt)
        
        puz_prompt = game_state._format_prompt("Enter Puzzle (letters/spaces only): ")
        puzzle = await utils.prompt_for_input(reader, writer, puz_prompt)

        if not all(c in string.ascii_letters + ' ' for c in puzzle) or not category:
            await game_state._display_text(writer, reader, "Invalid input. Puzzles can only contain letters and spaces. Canceled.", inverse=True); continue
        
        if _filter_bad_words(category) or _filter_bad_words(puzzle):
            await game_state._display_text(writer, reader, "Submission rejected by content filter.", inverse=True); continue

        puzzle_data = {"category": category.strip(), "puzzle": puzzle.upper().strip()}
        _save_puzzle_to_file(puzzle_data)
        game_state.puzzles.append(puzzle_data)
        await game_state._display_text(writer, reader, "Thank you! Your puzzle has been added to the game dictionary.", inverse=True)