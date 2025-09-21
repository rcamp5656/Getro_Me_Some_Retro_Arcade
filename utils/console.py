# C:\Getro_Me_Some_Retro_Arcade\utils\console.py

import asyncio
import logging

server_task = None
is_server_running = False

async def start_server_services(server_runner_func):
    """Starts the main server task."""
    global server_task, is_server_running
    if is_server_running:
        print("Server is already running.")
        return

    is_server_running = True
    logging.info("SERVER CONTROL: Start command issued.")
    print("Starting Getro Me Some Retro Arcade services...")
    server_task = asyncio.create_task(server_runner_func())

async def stop_server_services():
    """Stops the main server task gracefully."""
    global server_task, is_server_running
    if not is_server_running:
        print("Server is not running.")
        return

    logging.info("SERVER CONTROL: Stop command issued.")
    print("Stopping Getro Me Some Retro Arcade services...")
    if server_task:
        server_task.cancel()
        try:
            await server_task
        except asyncio.CancelledError:
            pass
    is_server_running = False
    logging.info("SERVER CONTROL: Server stopped successfully.")

async def cli(server_runner_func):
    """The main interactive command-line interface for managing the server."""
    print("Getro Me Some Retro Arcade Management Console")
    print("Type 'start' to run the BBS server, 'stop' to shut it down, or 'exit' to quit.")
    
    while True:
        try:
            command = await asyncio.to_thread(input, "> ")
            if command.lower() == 'start':
                await start_server_services(server_runner_func)
            elif command.lower() == 'stop':
                await stop_server_services()
            elif command.lower() == 'exit':
                if is_server_running:
                    await stop_server_services()
                print("Exiting management console.")
                break
            else:
                print(f"Unknown command: '{command}'")
        except (EOFError, KeyboardInterrupt):
            if is_server_running:
                await stop_server_services()
            print("\nExiting management console.")
            break