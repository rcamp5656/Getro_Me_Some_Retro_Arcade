# --- File: doors/hollywood_squares_intermission.py ---
import asyncio
import os
from utils import atascii_mod as utils

BAD_WORDS = ["POOP", "FART", "DANG", "HECK", "FOO", "ASS", "BUTT"]
QUESTION_FILE = "hollywood_squares_qs.txt"

def _filter_bad_words(text):
    for word in text.upper().split():
        if word in BAD_WORDS: return True
    return False

def _save_question_to_file(q_data):
    try:
        with open(QUESTION_FILE, 'a') as f:
            f.write(f"{q_data['q']}::{q_data['correct_a']}::{q_data['bluff_a']}\n")
    except Exception as e:
        print(f"Error saving question file: {e}")

async def run_intermission(game_state):
    """Allows human players to add new questions between games."""
    if game_state.is_single_player: return

    await game_state.broadcast("\n--- INTERMISSION ---", inverse=True)
    
    human_players = [
        (pid, game_state.players[pid], game_state.player_readers[pid])
        for pid in game_state.active_players
        if not pid.startswith("Bot_")
    ]

    for pid, writer, reader in human_players:
        if writer.is_closing(): continue
        
        prompt = game_state._format_prompt("Add a new question to the game? (y/n): ")
        choice = await utils.prompt_for_input(reader, writer, prompt)
        if choice.lower() != 'y': continue

        q_prompt = game_state._format_prompt("Enter the question: ")
        question = await utils.prompt_for_input(reader, writer, q_prompt)
        
        correct_prompt = game_state._format_prompt("Enter the CORRECT answer: ")
        correct_answer = await utils.prompt_for_input(reader, writer, correct_prompt)
        
        bluff_prompt = game_state._format_prompt("Enter a funny BLUFF answer: ")
        bluff_answer = await utils.prompt_for_input(reader, writer, bluff_prompt)

        if not all([question, correct_answer, bluff_answer]):
            await game_state._display_text(writer, reader, "All fields are required. Canceled.", inverse=True); continue

        if any(_filter_bad_words(text) for text in [question, correct_answer, bluff_answer]):
            await game_state._display_text(writer, reader, "Submission rejected by content filter.", inverse=True); continue

        q_data = {'q': question.strip(), 'correct_a': correct_answer.strip(), 'bluff_a': bluff_answer.strip()}
        _save_question_to_file(q_data)
        
        game_state.all_questions.append({'question': q_data['q'], 'correct_answer': q_data['correct_a'], 'bluff_answer': q_data['bluff_a']})
        
        await game_state._display_text(writer, reader, "Thank you! Your question has been added to the game dictionary.", inverse=True)