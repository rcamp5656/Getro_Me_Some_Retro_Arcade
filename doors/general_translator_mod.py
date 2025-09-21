# --- File: utils/general_translator_mod.py (FIXED) ---
import asyncio
import json
from pathlib import Path
from aiohttp import web

try:
    from .log_utils import log_error
    from . import platform_mod
except ImportError:
    log_error = print

def is_writer_closing(writer):
    """
    Checks if a writer object is closing, compatible with asyncio, asyncssh, and aiohttp.
    """
    if hasattr(writer, 'is_closing'):
        return writer.is_closing()
    if isinstance(writer, web.WebSocketResponse):
        return writer.closed
    return True

def _encode_to_bytes(message, platform_data):
    """Helper to encode a message to bytes based on platform config."""
    output_bytes = bytearray()
    for char in message:
        code = platform_data['char_to_code'].get(char, ord(char))
        output_bytes.append(code)
    return output_bytes

async def bbs_print(reader, writer, message, session_speed, platform_key, protocol):
    """
    Sends a message to a client, with a platform-specific character set and protocol.
    """
    if not writer or is_writer_closing(writer):
        return

    platform_data = platform_mod.PLATFORM_CONFIG.get(platform_key, platform_mod.PLATFORM_CONFIG['ansi'])
    control_codes = platform_data['control_codes']
    
    message = str(message)
    if 'clear_screen' in control_codes:
        if message == 'clear_screen':
            message = control_codes['clear_screen']
    if 'inverse' in message:
        message = message.replace('inverse', control_codes['inverse_on'])
        message += control_codes['inverse_off']
    
    # Send as JSON over WebSocket
    if protocol == 'websocket':
        await writer.send_str(message)
        return

    # Send as byte stream for Telnet/SSH
    delay = 0.033 if session_speed == '300' else 0.0
    try:
        # Handle platform-specific control codes that might be integers
        if isinstance(message, int):
            output_bytes = bytearray([message, control_codes['eol_byte']])
        else:
            output_bytes = _encode_to_bytes(str(message), platform_data)
            output_bytes.append(control_codes['eol_byte'])
        
        if delay > 0:
            for byte in output_bytes:
                writer.write(bytes([byte]))
                await writer.drain()
                await asyncio.sleep(delay)
        else:
            writer.write(output_bytes)
            await writer.drain()

    except (ConnectionResetError, BrokenPipeError, ConnectionError) as e:
        log_error(f"Connection error in bbs_print for {writer.get_extra_info('peername')}: {e}")
    except Exception as e:
        log_error(f"Unexpected error in bbs_print for {writer.get_extra_info('peername')}: {e}")

async def prompt_for_input(reader, writer, prompt, session_speed, platform_key, protocol):
    """
    Prompts the user for input using a platform-specific character set.
    """
    if not writer or is_writer_closing(writer):
        return ""
    
    platform_data = platform_mod.PLATFORM_CONFIG.get(platform_key, platform_mod.PLATFORM_CONFIG['ansi'])
    control_codes = platform_data['control_codes']
    
    # Handle WebSocket input separately
    if protocol == 'websocket':
        await writer.send_str(prompt)
        msg = await reader.receive_str()
        if msg is None: return ""
        return msg.strip()
    
    # Handle stream-based input
    try:
        prompt_bytes = _encode_to_bytes(prompt, platform_data)
        writer.write(prompt_bytes)
        await writer.drain()

        input_bytes = bytearray()
        while True:
            char_byte = await reader.read(1)
            if not char_byte: return ""
            char_code = char_byte[0]
            if char_code == control_codes['eol_byte'] or char_code == control_codes['cr_byte']:
                break
            elif char_code == control_codes['backspace_byte']:
                if input_bytes:
                    input_bytes.pop()
                    writer.write(control_codes['backspace_byte'] + b' ' + control_codes['backspace_byte'])
                    await writer.drain()
            elif 32 <= char_code < 127:
                input_bytes.append(char_code)
                writer.write(char_byte)
                await writer.drain()

        writer.write(control_codes['eol_byte'])
        await writer.drain()
        
        return "".join(platform_data['code_to_char'].get(c, '?') for c in input_bytes).strip()
    except (ConnectionResetError, BrokenPipeError, asyncio.IncompleteReadError):
        return ""

async def prompt_for_enter(reader, writer, session_speed, platform, protocol, prompt="Press [Enter] to continue..."):
    await prompt_for_input(reader, writer, f"\r{prompt}", session_speed, platform, protocol)

async def wait(duration):
    await asyncio.sleep(duration)
    
async def write_line_socket(reader, writer, message, platform, protocol, inverse=False):
    msg = f"inverse {message}" if inverse else message
    asyncio.create_task(bbs_print(reader, writer, msg, 'fast', platform, protocol))
    
async def get_input_socket(reader, writer, prompt, platform, protocol):
    return await prompt_for_input(reader, writer, prompt, 'fast', platform, protocol)