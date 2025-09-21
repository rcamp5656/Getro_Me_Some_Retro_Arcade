# C:\Getro_Me_Some_Retro_Arcade\utils\general_translator_mod.py

import asyncio
import time
import json
from pathlib import Path
from . import manufacturers_mod

# ANSI control codes
CLEAR_SCREEN = '\x1b[2J\x1b[H'

async def bbs_print(player, text, speed=0.01, end='\r\n'):
    """
    Sends a message to a client, with a platform-specific character set and speed.
    """
    if not player.writer or player.writer.is_closing():
        return

    text = str(text)
    
    # Use player's session speed
    delay = player.session_speed
    
    try:
        if player.platform == 'ANSI':
            # Send standard UTF-8 for ANSI terminals
            if text == CLEAR_SCREEN:
                player.writer.write(CLEAR_SCREEN.encode('utf-8'))
            else:
                for char in text:
                    player.writer.write(char.encode('utf-8'))
                    await player.writer.drain()
                    if delay > 0:
                        await asyncio.sleep(delay)
                player.writer.write(end.encode('utf-8'))
                await player.writer.drain()
        else:
            # Use platform-specific character sets for retro machines
            platform_config = manufacturers_mod.MANUFACTURERS_CONFIG.get(player.manufacturer, {}).get('models', {}).get(player.platform, {})
            char_to_code = platform_config.get('char_to_code', {})
            
            output_bytes = bytearray()
            for char in text:
                code = char_to_code.get(char, ord(char))
                output_bytes.append(code)
            
            player.writer.write(output_bytes)
            await player.writer.drain()
            
            if delay > 0:
                await asyncio.sleep(delay)

    except (ConnectionResetError, BrokenPipeError, asyncio.IncompleteReadError):
        pass

async def read_line(player, prompt="", echo=True):
    """
    Prompts the user for input using a platform-specific character set.
    """
    if not player.writer or player.writer.is_closing():
        return None
    
    line = ""
    try:
        await bbs_print(player, prompt, 0, end='')
        while True:
            char_data = await player.reader.read(1)
            char = char_data.decode('utf-8')
            if not char:
                return None
            
            if char == '\r' or char == '\n':
                await bbs_print(player, '\r\n', 0)
                return line
            
            if echo:
                await bbs_print(player, char, 0, end='')
            line += char
    except (ConnectionResetError, BrokenPipeError, asyncio.IncompleteReadError):
        return None
        
async def prompt_for_input(player, prompt, speed=0.01):
    return await read_line(player, prompt, echo=True)

async def prompt_for_enter(player, prompt="Press [Enter] to continue..."):
    await read_line(player, f"\r\n{prompt}", echo=True)

async def wait(duration):
    await asyncio.sleep(duration)
    
def get_current_time_gmt():
    return time.strftime("%Y-%m-%d %H:%M:%S GMT", time.gmtime())

def json_serializer(obj):
    if isinstance(obj, bytes):
        return obj.hex()
    raise TypeError(f'Object of type {obj.__class__.__name__} is not JSON serializable')