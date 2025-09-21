# --- File: doors/the_price_is_right_intermission.py ---
import asyncio
import string
import os
from utils import atascii_mod as utils

BAD_WORDS = ["POOP", "FART", "DANG", "HECK", "FOO", "ASS", "BUTT"]
ITEM_FILE = "price_is_right_items.txt"

def _filter_bad_words(text):
    for word in text.upper().split():
        if word in BAD_WORDS: return True
    return False

def _save_item_to_file(item_data):
    try:
        with open(ITEM_FILE, 'a') as f:
            f.write(f"{item_data['year']}:{item_data['name']}:{item_data['price']}\n")
    except Exception as e:
        print(f"Error saving item file: {e}")

async def run_intermission(game_state):
    """Allows human players to add new items between games."""
    if game_state.is_single_player: return

    await game_state.broadcast("\n--- INTERMISSION ---", inverse=True)
    
    human_players = [
        (pid, game_state.players[pid], game_state.player_readers[pid])
        for pid in game_state.active_players
        if not pid.startswith("Bot_")
    ]

    for pid, writer, reader in human_players:
        if writer.is_closing(): continue
        
        prompt = game_state._format_prompt("Add a new item to the game? (y/n): ")
        choice = await utils.prompt_for_input(reader, writer, prompt)
        if choice.lower() != 'y': continue

        year_prompt = game_state._format_prompt("Year of Item (e.g., 1985): ")
        year_str = await utils.prompt_for_input(reader, writer, year_prompt)
        
        name_prompt = game_state._format_prompt("Name of Item: ")
        name = await utils.prompt_for_input(reader, writer, name_prompt)
        
        price_prompt = game_state._format_prompt("Price (whole dollars, e.g., 199): ")
        price_str = await utils.prompt_for_input(reader, writer, price_prompt)

        try:
            year = int(year_str); price = int(price_str)
            if not 1900 < year < 2025 or price <= 0: raise ValueError
        except (ValueError, TypeError):
            await game_state._display_text(writer, reader, "Invalid year or price. Canceled.", inverse=True); continue
        
        if not name:
            await game_state._display_text(writer, reader, "Item name is required. Canceled.", inverse=True); continue

        if any(_filter_bad_words(text) for text in [name, str(year), str(price)]):
            await game_state._display_text(writer, reader, "Submission rejected by content filter.", inverse=True); continue

        item_data = {'year': year, 'name': name.strip(), 'price': price}
        _save_item_to_file(item_data)
        
        game_state.all_items.append(item_data)
        
        await game_state._display_text(writer, reader, "Thank you! Your item has been added to the prize list.", inverse=True)