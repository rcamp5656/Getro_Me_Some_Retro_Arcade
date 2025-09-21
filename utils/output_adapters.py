# C:\Getro_Me_Some_Retro_Arcade\utils\output_adapters.py

import json
from . import general_translator_mod as translator

class TelnetOutputAdapter:
    """Handles output for a traditional Telnet connection."""
    def __init__(self, reader, writer, player):
        self.reader = reader
        self.writer = writer
        self.player = player

    async def send_text(self, text, end='\r\n'):
        # Re-uses your existing translator for platform-specific text
        await translator.bbs_print(self.player, text, end=end)

    async def read_line(self, prompt=""):
        return await translator.read_line(self.player, prompt)

    async def clear_screen(self):
        # The translator handles the correct clear screen code
        await translator.bbs_print(self.player, translator.CLEAR_SCREEN)

class WebSocketOutputAdapter:
    """Handles output for the bitmapped web client via JSON commands."""
    def __init__(self, websocket, input_queue):
        self.ws = websocket
        self.input_queue = input_queue

    async def send_command(self, command):
        """Helper to send a JSON command to the web client."""
        if not self.ws.closed:
            await self.ws.send_str(json.dumps(command))

    async def send_text(self, text, end='\n'):
        # For web client, we send text with a single newline
        await self.send_command({"action": "draw_text", "text": text + end})

    async def read_line(self, prompt=""):
        # For websockets, we send the prompt and then wait for the main
        # server loop to put a response from the client into our queue.
        if prompt:
            await self.send_command({"action": "draw_text", "text": prompt})
        
        # Wait for the next line of input from the client
        line = await self.input_queue.get()
        return line

    async def clear_screen(self):
        await self.send_command({"action": "clear_screen"})
        await self.send_command({"action": "set_cursor", "x": 0, "y": 0})
        
    async def set_charset(self, url):
        await self.send_command({"action": "set_charset", "url": url})