# --- File: utils/web_mod.py ---
import asyncio
from pathlib import Path
from aiohttp import web, WSMsgType

# Updated to import the new generic proxy function
from .general_translator_mod import prompt_for_input, bbs_print
from ..server import handle_websocket_client, TELNET_PORT, TELNETS_PORT
from .proxy_mod import run_telnet_proxy, run_generic_proxy

WEB_CLIENT_ROOT = Path(__file__).parent.parent / 'web_client'

async def websocket_handler(request):
    ws = web.WebSocketResponse()
    await ws.prepare(request)
    
    # Menu is expanded with new proxy options
    await ws.send_str("Welcome to the ATASCII Arcade Web Client!")
    await ws.send_str("Please select your connection type:")
    await ws.send_str("1. WebSocket Session (default)")
    await ws.send_str("2. Telnet Proxy to this BBS")
    await ws.send_str("3. TelnetS Proxy to this BBS")
    await ws.send_str("4. HTTP Proxy to this BBS")
    await ws.send_str("5. HTTPS Proxy to this BBS")
    await ws.send_str("Enter a number > ")
    
    msg = await ws.receive()
    choice = msg.data.strip() if msg.type == WSMsgType.TEXT else '1'
    
    if choice == '2':
        # Legacy Telnet proxy still works
        await run_telnet_proxy(ws, ws, '127.0.0.1', 1983, use_ssl=False)
    elif choice == '3':
        # TelnetS now correctly uses the generic proxy with SSL
        await run_generic_proxy(ws, ws, '127.0.0.1', 992, use_ssl=True)
    elif choice == '4':
        # New: HTTP proxy (no SSL)
        await run_generic_proxy(ws, ws, '127.0.0.1', 7777, use_ssl=False)
    elif choice == '5':
        # New: HTTPS proxy (with SSL)
        await run_generic_proxy(ws, ws, '127.0.0.1', 443, use_ssl=True)
    else:
        # Default WebSocket session
        await handle_websocket_client(ws, ws)

    return ws

async def serve_index(request):
    return web.FileResponse(WEB_CLIENT_ROOT / 'index.html')

async def init_web_server(port):
    app = web.Application()
    app.router.add_get('/', serve_index)
    app.router.add_get('/ws', websocket_handler)
    app.router.add_static('/', WEB_CLIENT_ROOT)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, '0.0.0.0', port)
    await site.start()
    print(f"Web server started on port {port}")
    return runner