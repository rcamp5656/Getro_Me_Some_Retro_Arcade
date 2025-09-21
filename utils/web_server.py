# --- File: web_server.py ---

import os
import asyncio
import logging
import json
from aiohttp import web

# --- Local Module Imports ---
from utils import config_loader
from utils.connection_manager import load_banned_ips, check_and_ban_ip
from utils.bbs_session import BBSSession
from utils.output_adapters import WebSocketOutputAdapter
from utils import web_mod

# Configure logging, just like in server.py
logging.basicConfig(level=logging.INFO, format='[%(asctime)s] %(message)s', datefmt='%Y-%m-%d %H:%M:%S')

# --- Global Server State ---
SERVER_STATE = {
    'PLAYERS': {},  # Live user sessions
    'SERVER_START_TIME': asyncio.get_event_loop().time(),
    'config': config_loader.CONFIG  # Load config once
}

# ==============================================================================
# CONNECTION HANDLERS
# ==============================================================================

async def websocket_handler(request):
    """Handles a new Web Client connection."""
    ws = web.WebSocketResponse()
    await ws.prepare(request)
    
    addr = request.remote
    if not addr or not check_and_ban_ip(addr)[0]:
        await ws.close(); return

    logging.info(f"WebSocket client connected from {addr}")

    input_queue = asyncio.Queue()

    # 1. Create the WebSocket "Mouth"
    adapter = WebSocketOutputAdapter(ws, input_queue)

    # 2. Create a session "Brain" with the WebSocket mouth
    # Pass the adapter and server state to the BBSSession
    session = BBSSession(adapter, SERVER_STATE)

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
        session_task.cancel()  # Ensure the session task is cleaned up on disconnect
        logging.info(f"WebSocket client from {addr} disconnected.")
        # Wait for the task to finish canceling
        await asyncio.gather(session_task, return_exceptions=True)

    return ws

async def character_set_api_handler(request):
    """API endpoint to serve character set files."""
    manufacturer = request.match_info.get('manufacturer', 'unknown').lower()
    computer = request.match_info.get('computer', 'unknown').lower()
    charset_path = f"utils/charsets/{manufacturer}/{computer}.json"
    try:
        with open(charset_path, 'r') as f:
            data = json.load(f)
        return web.json_response(data)
    except FileNotFoundError:
        return web.json_response({"error": "Character set not found"}, status=404)

# ==============================================================================
# SERVER INITIALIZATION
# ==============================================================================

async def run_web_server():
    """Initializes and starts only the web server services."""
    config = SERVER_STATE['config']
    
    # Load the banned IPs list
    load_banned_ips()
    
    try:
        app = web.Application()
        web_mod.setup_web_routes(app, websocket_handler, character_set_api_handler)

        runner = web.AppRunner(app)
        await runner.setup()

        http_port = config.get('HTTP_PORT', 8080)
        http_site = web.TCPSite(runner, '0.0.0.0', http_port)
        await http_site.start()
        logging.info(f"✅ Dedicated Web/WebSocket service listening on {'0.0.0.0'}:{http_port}")

    except Exception as e:
        logging.error(f"❌ Web service failed to start: {e}", exc_info=True)
        return

    logging.info("--- Web service is running. ---")
    await asyncio.Event().wait()  # Keep the server running until interrupted

# ==============================================================================
# MAIN ENTRY POINT
# ==============================================================================
if __name__ == "__main__":
    if not os.path.exists("system_keys"): os.makedirs("system_keys")
    try:
        # Run the web server directly
        asyncio.run(run_web_server())
    except KeyboardInterrupt:
        logging.info("Web server shut down.")