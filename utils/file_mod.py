# --- File: utils/file_mod.py (FIXED) ---
import aiosqlite
import base64
import os
import binascii # Added for specific Base64 errors

from . import general_translator_mod as utils
from . import log_utils

DB_FILE = "bbs.sqlite"
FILE_DIR = "BBS_FILES"

# Constants to replace magic numbers and hardcoded values
PAUSE_DURATION = 1.5
LIST_TRUNCATION_LENGTH = 14
LIST_FULL_LENGTH = 16
UPLOADER_TRUNCATION_LENGTH = 8
UPLOADER_FULL_LENGTH = 10
DESCRIPTION_TRUNCATION_LENGTH = 25
DESCRIPTION_FULL_LENGTH = 27
DOWNLOAD_CHUNK_SIZE = 76

async def _ensure_db_setup():
    """Ensures the 'files' table exists in the database."""
    async with aiosqlite.connect(DB_FILE) as db:
        await db.execute('''
            CREATE TABLE IF NOT EXISTS files (
                id INTEGER PRIMARY KEY, filename TEXT UNIQUE, description TEXT,
                uploader_handle TEXT, timestamp DATETIME DEFAULT CURRENT_TIMESTAMP, filesize INTEGER
            )''')
        await db.commit()

async def run_file_menu(player):
    """Main menu loop for the file transfer section."""
    await _ensure_db_setup()
    while True:
        await utils.bbs_print(player.reader, player.writer, utils.CLEAR_SCREEN, player.session_speed)
        await utils.bbs_print(player.reader, player.writer, "--- File Transfers ---", player.session_speed, inverse=True)
        await utils.bbs_print(player.reader, player.writer, "(L)ist Files", player.session_speed)
        await utils.bbs_print(player.reader, player.writer, "(U)pload File", player.session_speed)
        await utils.bbs_print(player.reader, player.writer, "(D)ownload File", player.session_speed)
        await utils.bbs_print(player.reader, player.writer, "(Q)uit to Main Arcade", player.session_speed)
        
        choice = await utils.prompt_for_input(player.reader, player.writer, "\rYour choice: ", player.session_speed)
        if not choice or choice.lower() == 'q':
            break
            
        choice = choice.lower()
        if choice == 'l':
            await list_files(player)
        elif choice == 'u':
            await upload_file(player)
        elif choice == 'd':
            await download_file(player)

async def list_files(player):
    """Displays a list of available files from the database."""
    await utils.bbs_print(player.reader, player.writer, utils.CLEAR_SCREEN, player.session_speed)
    await utils.bbs_print(player.reader, player.writer, "--- Available Files ---", player.session_speed, inverse=True)
    async with aiosqlite.connect(DB_FILE) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM files ORDER BY id") as cursor:
            files = await cursor.fetchall()
            
    if not files:
        await utils.bbs_print(player.reader, player.writer, "No files have been uploaded yet.", player.session_speed)
    else:
        # Improved formatting with consistent widths
        header = f"{'ID':<2} | {'Filename':<{LIST_FULL_LENGTH}} | {'Uploader':<{UPLOADER_FULL_LENGTH}} | {'Size (bytes)':<12} | {'Description'}"
        await utils.bbs_print(player.reader, player.writer, header, player.session_speed)
        await utils.bbs_print(player.reader, player.writer, "-" * (len(header) + 2), player.session_speed)
        for f in files:
            # Truncate long fields using concise f-string formatting
            filename = (f['filename'][:LIST_TRUNCATION_LENGTH] + '..') if len(f['filename']) > LIST_FULL_LENGTH else f['filename']
            uploader = (f['uploader_handle'][:UPLOADER_TRUNCATION_LENGTH] + '..') if len(f['uploader_handle']) > UPLOADER_FULL_LENGTH else f['uploader_handle']
            desc = (f['description'][:DESCRIPTION_TRUNCATION_LENGTH] + '..') if len(f['description']) > DESCRIPTION_FULL_LENGTH else f['description']
            
            await utils.bbs_print(player.reader, player.writer, f"{f['id']:<2} | {filename:<{LIST_FULL_LENGTH}} | {uploader:<{UPLOADER_FULL_LENGTH}} | {f['filesize']:<12} | {desc}", player.session_speed)
            
    await utils.prompt_for_enter(player.reader, player.writer, player.session_speed)

async def upload_file(player):
    """Handles the Base64 upload process with improved error handling."""
    await utils.bbs_print(player.reader, player.writer, utils.CLEAR_SCREEN, player.session_speed)
    filename = await utils.prompt_for_input(player.reader, player.writer, "Filename (e.g., image.jpg): ", player.session_speed)
    if not filename or ' ' in filename:
        await _display_error_and_pause(player, "Invalid filename. No spaces allowed.")
        return
    
    desc = await utils.prompt_for_input(player.reader, player.writer, "Brief description: ", player.session_speed)
    await utils.bbs_print(player.reader, player.writer, "Please paste the Base64 encoded content now.", player.session_speed)
    await utils.bbs_print(player.reader, player.writer, "Type '/end' on a new line when finished.", player.session_speed)
    
    base64_data = ""
    while True:
        line = await utils.prompt_for_input(player.reader, player.writer, "", player.session_speed)
        if line.strip().lower() == '/end':
            break
        base64_data += line.strip()
        
    try:
        decoded_data = base64.b64decode(base64_data)
        filepath = os.path.join(FILE_DIR, filename)
        
        with open(filepath, "wb") as f:
            f.write(decoded_data)
            
        filesize = os.path.getsize(filepath)
        
        async with aiosqlite.connect(DB_FILE) as db:
            await db.execute("INSERT INTO files (filename, description, uploader_handle, filesize) VALUES (?, ?, ?, ?)",
                             (filename, desc, player.name, filesize))
            await db.commit()
            
        await utils.bbs_print(player.reader, player.writer, "\rUpload successful!", player.session_speed)
        log_utils.log_message(f"FILES: {player.name} uploaded '{filename}' ({filesize} bytes)")
    except (binascii.Error, ValueError):
        await _display_error_and_pause(player, "Invalid Base64 data. Upload failed.")
        log_utils.log_error(f"FILES: Upload failed for {player.name}. Reason: Invalid Base64 data.")
    except (OSError, aiosqlite.Error) as e:
        await _display_error_and_pause(player, f"A server error occurred: {e}")
        log_utils.log_error(f"FILES: Upload failed for {player.name}. Reason: {e}")
    finally:
        await utils.prompt_for_enter(player.reader, player.writer, player.session_speed)

async def download_file(player):
    """Handles the Base64 download process."""
    await utils.bbs_print(player.reader, player.writer, utils.CLEAR_SCREEN, player.session_speed)
    file_id_str = await utils.prompt_for_input(player.reader, player.writer, "Enter the ID of the file to download: ", player.session_speed)
    
    if not file_id_str or not file_id_str.isdigit():
        await _display_error_and_pause(player, "Invalid ID. Please enter a number.")
        return
    
    async with aiosqlite.connect(DB_FILE) as db:
        async with db.execute("SELECT filename FROM files WHERE id=?", (int(file_id_str),)) as cursor:
            result = await cursor.fetchone()
            
    if not result:
        await _display_error_and_pause(player, "File ID not found.")
        return
        
    filename = result[0]
    filepath = os.path.join(FILE_DIR, filename)
    
    if not os.path.exists(filepath):
        await _display_error_and_pause(player, "Error: File is missing from server storage.")
        return
        
    await utils.bbs_print(player.reader, player.writer, f"\rPreparing '{filename}' for Base64 transfer...", player.session_speed)
    await utils.prompt_for_enter(player.reader, player.writer, player.session_speed, prompt="Press [Enter] to begin transfer...")
    
    await utils.bbs_print(player.reader, player.writer, "\r--- BASE64 START ---", player.session_speed)

    # Read and encode the file in chunks to prevent memory issues
    try:
        with open(filepath, "rb") as f:
            while True:
                chunk = f.read(DOWNLOAD_CHUNK_SIZE)
                if not chunk:
                    break
                encoded_chunk = base64.b64encode(chunk)
                await utils.bbs_print(player.reader, player.writer, encoded_chunk.decode('ascii'), player.session_speed)
        
        await utils.bbs_print(player.reader, player.writer, "--- BASE64 END ---", player.session_speed)
        log_utils.log_message(f"FILES: {player.name} downloaded '{filename}'")
        await utils.prompt_for_enter(player.reader, player.writer, player.session_speed, prompt="Download complete. Press [Enter] to return...")
    except OSError as e:
        await _display_error_and_pause(player, f"An error occurred during file read: {e}")
        log_utils.log_error(f"FILES: Download failed for {player.name}. Reason: {e}")

async def _display_error_and_pause(player, message):
    """Helper function to display an error, pause, and clear the screen."""
    await utils.bbs_print(player.reader, player.writer, message, player.session_speed)
    await utils.wait(PAUSE_DURATION)
    await utils.bbs_print(player.reader, player.writer, utils.CLEAR_SCREEN, player.session_speed)