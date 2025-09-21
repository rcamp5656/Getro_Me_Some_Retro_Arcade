# C:\Atari_BBS\proxy_manager.py

import socket
import time

# Import the same port configuration used by the server
from utils.initialize_mod import PORTS, HOST_LOCAL

def test_connection(service_name, port):
    """Attempts to make a basic connection to a service on a given port."""
    try:
        # We use HOST_LOCAL ('127.0.0.1') because we are connecting to a server
        # running on the same machine.
        with socket.create_connection((HOST_LOCAL, port), timeout=2) as sock:
            print(f"✅ Success: Connection to {service_name} on port {port} is active.")
            # In a real proxy, you would start transferring data here.
    except ConnectionRefusedError:
        print(f"❌ Error: Connection to {service_name} on port {port} was refused.")
    except socket.timeout:
        print(f"🟡 Timeout: Connection to {service_name} on port {port} timed out.")
    except Exception as e:
        print(f"❌ Error: An unexpected error occurred for {service_name} on port {port}: {e}")

def main():
    """Main function to test connections to all configured server services."""
    print("--- Starting Connection and Proxy Manager ---")
    print("Attempting to connect to all active services...\n")

    # Iterate through all the services defined in the PORTS dictionary
    for service, port_info in PORTS.items():
        if isinstance(port_info, list):
            # Handle multi-port services like SSH
            for p in port_info:
                test_connection(service.upper(), p)
        else:
            # Handle single-port services
            test_connection(service.upper(), port_info)
        
        time.sleep(0.5) # Small delay between connection attempts

    print("\n--- Connection Test Complete ---")


if __name__ == "__main__":
    main()