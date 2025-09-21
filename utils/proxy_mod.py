# --- File: utils/proxy_mod.py ---
import asyncio
import ssl
from .general_translator_mod import bbs_print

async def run_generic_proxy(reader, writer, server_host, server_port, use_ssl=False):
    """
    Acts as a generic TCP proxy, forwarding data between a client (like a WebSocket)
    and a target server. Can handle standard and SSL/TLS connections.
    """
    target_writer = None
    try:
        # Use a default SSL context for secure connections if use_ssl is True
        ssl_context = ssl.create_default_context() if use_ssl else None
        
        target_reader, target_writer = await asyncio.open_connection(
            server_host, server_port, ssl=ssl_context
        )
        
        async def forward_to_target():
            while True:
                data = await reader.read(4096)
                if not data:
                    break
                target_writer.write(data)
                await target_writer.drain()

        async def forward_to_client():
            while True:
                data = await target_reader.read(4096)
                if not data:
                    break
                writer.write(data)
                await writer.drain()
        
        await asyncio.gather(forward_to_target(), forward_to_client())
        
    except (ConnectionResetError, BrokenPipeError, ConnectionError, FileNotFoundError, ssl.SSLError, OSError) as e:
        # The reader is now required for bbs_print
        await bbs_print(reader, writer, f"Connection to target server failed: {e}", 'fast', 'ansi', 'websocket')
    finally:
        if 'target_writer' in locals() and target_writer:
            target_writer.close()
            await target_writer.wait_closed()

async def run_telnet_proxy(reader, writer, server_host, server_port):
    """
    A specific implementation of the generic proxy for standard Telnet connections.
    """
    await run_generic_proxy(reader, writer, server_host, server_port, use_ssl=False)