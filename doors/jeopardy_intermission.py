# --- File: doors/jeopardy_intermission.py ---
import asyncio
import string
import os
from utils import atascii_mod as utils

BAD_WORDS = ["POOP", "FART", "DANG", "HECK", "FOO", "ASS", "BUTT"]
CLUE_FILE = "jeopardy_clues.txt"

def _filter_bad_words(text):
    for word in text.upper().split():
        if word in BAD_WORDS: return True
    return False

def _save_clue_to_file(clue_data):
    try:
        with open(CLUE_FILE, 'a') as f:
            f.write(f"{clue_data['cat']}:{clue_data['val']}:{clue_data['q']}:{clue_data['a']}\n")
    except Exception as e:
        print(f"Error saving clue file: {e}")

async def run_intermission(game_state):
    """Allows human players to add new clues between games."""
    if game_state.is_single_player: return

    await game_state.broadcast("\n--- INTERMISSION ---", inverse=True)
    
    human_players = [
        (pid, game_state.players[pid], game_state.player_readers[pid])
        for pid in game_state.active_players
        if not pid.startswith("Bot_")
    ]

    for pid, writer, reader in human_players:
        if writer.is_closing(): continue
        
        prompt = game_state._format_prompt("Add a new clue to the game? (y/n): ")
        choice = await utils.prompt_for_input(reader, writer, prompt)
        if choice.lower() != 'y': continue

        cat_prompt = game_state._format_prompt("Category (e.g., 80s MOVIES): ")
        category = await utils.prompt_for_input(reader, writer, cat_prompt)
        
        val_prompt = game_state._format_prompt("Value (200, 400, 600, 800, or 1000): ")
        val_str = await utils.prompt_for_input(reader, writer, val_prompt)
        
        q_prompt = game_state._format_prompt("Question / Clue Text: ")
        question = await utils.prompt_for_input(reader, writer, q_prompt)
        
        a_prompt = game_state._format_prompt("Answer (in the form 'Who is...' or 'What is...'): ")
        answer = await utils.prompt_for_input(reader, writer, a_prompt)

        try:
            val = int(val_str)
            if val not in [200, 400, 600, 800, 1000]: raise ValueError
        except ValueError:
            await game_state._display_text(writer, reader, "Invalid value. Canceled.", inverse=True); continue
        
        if not all([category, question, answer]):
            await game_state._display_text(writer, reader, "All fields are required. Canceled.", inverse=True); continue

        if "what is" not in answer.lower() and "who is" not in answer.lower():
            await game_state._display_text(writer, reader, "Answer must start with 'Who is' or 'What is'. Canceled.", inverse=True); continue

        if any(_filter_bad_words(text) for text in [category, question, answer]):
            await game_state._display_text(writer, reader, "Submission rejected by content filter.", inverse=True); continue

        clue_data = {'cat': category.strip(), 'val': val, 'q': question.strip(), 'a': answer.strip()}
        _save_clue_to_file(clue_data)
        
        game_state.all_clues.setdefault(clue_data['cat'], []).append({'value': val, 'q': clue_data['q'], 'a': clue_data['a'], 'played': False})
        
        await game_state._display_text(writer, reader, "Thank you! Your clue has been added to the game dictionary.", inverse=True)