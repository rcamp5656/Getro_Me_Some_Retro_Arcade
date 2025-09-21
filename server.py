# C:\Getro_Me_Some_Retro_Arcade\server.py (FINAL)

import os
import asyncio
import logging
import json
from aiohttp import web

# --- Local Module Imports ---
from utils import config_loader
from utils.connection_manager import load_banned_ips, check_and_ban_ip
from utils.console import cli
from utils.bbs_session import BBSSession # The "Brain"
from utils.output_adapters import TelnetOutputAdapter, WebSocketOutputAdapter # The "Mouths"

logging.basicConfig(level=logging.INFO, format='[%(asctime)s] %(message)s', datefmt='%Y-%m-%d %H:%M:%S')

# --- Global Server State ---
SERVER_STATE = {
    'PLAYERS': {}, # Live user sessions
    'SERVER_START_TIME': asyncio.get_event_loop().time(),
    'config': config_loader.CONFIG # Load config once
}

# ==============================================================================
# CONNECTION HANDLERS
# ==============================================================================

async def telnet_handler(reader, writer):
    """Handles a new traditional Telnet connection."""
    addr = writer.get_extra_info('peername')
    if not addr or not check_and_ban_ip(addr[0])[0]:
        writer.close(); await writer.wait_closed(); return
    
    logging.info(f"Telnet connection from {addr[0]}")
    
    # The Telnet adapter needs a placeholder player object to start
    from utils.player import Player
    temp_player = Player(reader, writer)
    
    # 1. Create the Telnet "Mouth"
    adapter = TelnetOutputAdapter(reader, writer, temp_player)
    
    # 2. Create a session "Brain" with the Telnet mouth
    session = BBSSession(reader, writer, SERVER_STATE, adapter)
    
    # 3. Run the session
    await session.run()

async def websocket_handler(request):
    """Handles a new Web Client connection."""
    ws = web.WebSocketResponse()
    await ws.prepare(request)
    logging.info(f"WebSocket client connected from {request.remote}")

    input_queue = asyncio.Queue()

    # 1. Create the WebSocket "Mouth"
    adapter = WebSocketOutputAdapter(ws, input_queue)
    
    # 2. Create a session "Brain" with the WebSocket mouth
    session = BBSSession(None, None, SERVER_STATE, adapter) # Reader/Writer not needed for WS
    
    # 3. Run the session logic as a background task
    session_task = asyncio.create_task(session.run())

    # Main loop to receive input from the web client
    try:
        async for msg in ws:
            if msg.type == web.WSMsgType.TEXT:
                # Put user input into the queue for the session to read
                await input_queue.put(msg.data)
            elif msg.type == web.WSMsgType.ERROR:
                break
    finally:
        session_task.cancel() # Ensure the session task is cleaned up on disconnect
        logging.info(f"WebSocket client from {request.remote} disconnected.")
    
    return ws

async def character_set_api_handler(request):
    """API endpoint to serve character set files."""
    manufacturer = request.match_info.get('manufacturer', 'unknown').lower()
    computer = request.match_info.get('computer', 'unknown').lower()
    charset_path = f"utils/charsets/{manufacturer}/{computer}.json"
    try:
        with open(charset_path, 'r') as f: data = json.load(f)
        return web.json_response(data)
    except FileNotFoundError:
        return web.json_response({"error": "Character set not found"}, status=404)

# ==============================================================================
# SERVER INITIALIZATION
# ==============================================================================

async def run_all_servers():
    """Initializes and starts all server services."""
    config = SERVER_STATE['config']
    tasks_to_gather = []

    try:
        # --- Start Telnet Service ---
        telnet_server = await asyncio.start_server(telnet_handler, '0.0.0.0', config['TELNET_PORT'])
        logging.info(f"✅ Telnet service listening on {telnet_server.sockets[0].getsockname()}")
        tasks_to_gather.append(telnet_server.serve_forever())

        # --- Start Web Services ---
        app = web.Application()
        app.router.add_get('/ws', websocket_handler)
        app.router.add_get('/api/charset/{manufacturer}/{computer}', character_set_api_handler)
        app.router.add_static('/', 'web_client')
        runner = web.AppRunner(app)
        await runner.setup()
        
        http_port = config.get('HTTP_PORT', 80)
        http_site = web.TCPSite(runner, '0.0.0.0', http_port)
        await http_site.start()
        logging.info(f"✅ Web/WebSocket service listening on {'0.0.0.0'}:{http_port}")
        
        api_site = web.TCPSite(runner, '0.0.0.0', 8080)
        await api_site.start()
        logging.info(f"✅ Character Set API listening on {'0.0.0.0'}:8080")

    except Exception as e:
        logging.error(f"❌ A service failed to start: {e}", exc_info=True)
        return

    logging.info("--- All services are running. ---")
    await asyncio.gather(*tasks_to_gather)

# ==============================================================================
# MAIN ENTRY POINT
# ==============================================================================
if __name__ == "__main__":
    if not os.path.exists("system_keys"): os.makedirs("system_keys")
    load_banned_ips()
    try:
        asyncio.run(cli(run_all_servers))
    except KeyboardInterrupt:
        logging.info("Management console shut down.")