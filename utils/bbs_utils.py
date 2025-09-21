# C:\Atari_BBS\utils\bbs_utils.py

import time
import json
import asyncio

async def bbs_print(player, text, speed=0.01):
    for char in text:
        player.writer.write(char.encode('utf-8'))
        await player.writer.drain()
        if speed > 0:
            await asyncio.sleep(speed)

async def read_line(player, prompt="", echo=True):
    line = ""
    player.writer.write(prompt.encode('utf-8'))
    await player.writer.drain()
    while True:
        char_data = await player.reader.read(1)
        char = char_data.decode('utf-8')
        if not char:
            return None
        
        if char == '\r' or char == '\n':
            player.writer.write(b'\r\n')
            await player.writer.drain()
            return line
        
        if echo:
            player.writer.write(char.encode('utf-8'))
            await player.writer.drain()
        line += char

def get_current_time_gmt():
    return time.strftime("%Y-%m-%d %H:%M:%S GMT", time.gmtime())
    
def json_serializer(obj):
    if isinstance(obj, bytes):
        return obj.hex()
    raise TypeError(f'Object of type {obj.__class__.__name__} is not JSON serializable')