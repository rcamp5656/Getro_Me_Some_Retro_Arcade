# Filename: bbs_simulator_toggle.py
# Path:     (Project Root)/
# Author:   [Your Name]
# Date:     2025-09-12
#
# Description: A Python script to simulate a classic BBS. The '.speed' command
#              toggles the entire system's output speed between
#              normal and a simulated 300 baud.

import time
import sys

# --- Constants and Configuration ---
BAUD_RATE = 300
BITS_PER_CHAR = 10
CHAR_DELAY = 1.0 / (BAUD_RATE / BITS_PER_CHAR)

# --- Core Printing Function ---
def bbs_print(text, is_baud_mode, end='\r'):
    """
    A custom print function that can simulate 300 baud speed.
    Checks the is_baud_mode flag to determine print speed.
    """
    if is_baud_mode:
        for char in str(text):
            sys.stdout.write(char)
            sys.stdout.flush()
            time.sleep(CHAR_DELAY)
        sys.stdout.write(end)
        sys.stdout.flush()
    else:
        sys.stdout.write(text + end)
        sys.stdout.flush()

# --- Sub-Menus ---
def message_menu(user_name, is_baud_mode):
    """Handles the message base sub-menu, respecting the baud mode."""
    while True:
        bbs_print("--- Message Base ---", is_baud_mode)
        bbs_print("R) Read Messages", is_baud_mode)
        bbs_print("P) Post a New Message", is_baud_mode)
        bbs_print("Q) Quit to Main Menu", is_baud_mode)
        bbs_print("--------------------", is_baud_mode)
        
        bbs_print("Message Base> ", is_baud_mode, end='')
        choice = input().upper()

        if choice == 'R':
            bbs_print("--> No new messages for you.", is_baud_mode)
        elif choice == 'P':
            bbs_print("--> Access denied.", is_baud_mode)
        elif choice == 'Q':
            bbs_print("--> Returning to Main Menu...", is_baud_mode)
            time.sleep(1)
            return
        else:
            bbs_print(f"--> Unknown command '{choice}'.", is_baud_mode)

def bulletin_menu(is_baud_mode):
    """Handles the bulletin board sub-menu, respecting the baud mode."""
    while True:
        bbs_print("--- System Bulletins ---", is_baud_mode)
        bbs_print("1) Welcome to the System!", is_baud_mode)
        bbs_print("2) System Rules", is_baud_mode)
        bbs_print("Q) Quit to Main Menu", is_baud_mode)
        bbs_print("------------------------", is_baud_mode)

        bbs_print("Bulletin Menu> ", is_baud_mode, end='')
        choice = input().upper()
        
        if choice == '1':
            bbs_print("--> Bulletin 1: Welcome! We are glad you called.", is_baud_mode)
        elif choice == '2':
            bbs_print("--> Bulletin 2: RULE #1 - Have fun.", is_baud_mode)
        elif choice == 'Q':
            bbs_print("--> Returning to Main Menu...", is_baud_mode)
            time.sleep(1)
            return
        else:
            bbs_print(f"--> Unknown command '{choice}'.", is_baud_mode)

# --- Main Program Logic ---
def main_system():
    """Contains the main logic and the primary user interface loop."""
    is_baud_mode = False
    
    bbs_print("Please enter your name: ", is_baud_mode, end='')
    user_name = input()
    bbs_print(f"Welcome to the system, {user_name}!", is_baud_mode)
    
    location = [0, 0]

    while True:
        bbs_print("--- Main Menu ---", is_baud_mode)
        bbs_print("M) Message Base       B) Bulletins", is_baud_mode)
        bbs_print("F) File Selection     .speed) Speed Toggle", is_baud_mode)
        bbs_print("G) Goodbye (Log off)", is_baud_mode)
        bbs_print("--- Navigation ---", is_baud_mode)
        bbs_print("N) North  W) West  E) East  S) South", is_baud_mode)
        bbs_print("------------------", is_baud_mode)

        bbs_print("Your choice: ", is_baud_mode, end='')
        command = input().upper()

        if command == 'M':
            message_menu(user_name, is_baud_mode)
        elif command == 'B':
            bulletin_menu(is_baud_mode)
        elif command == 'F':
            bbs_print("--> File Section is currently under construction.", is_baud_mode)
        elif command == '.SPEED':
            is_baud_mode = not is_baud_mode
            if is_baud_mode:
                bbs_print("--> 300 Baud Simulation: ACTIVATED", is_baud_mode)
            else:
                bbs_print("--> Normal Speed: RESTORED", is_baud_mode)
        elif command == 'N':
            location[1] += 1
            bbs_print(f"--> You walk North. Coords: ({location[0]}, {location[1]}).", is_baud_mode)
        elif command == 'S':
            location[1] -= 1
            bbs_print(f"--> You walk South. Coords: ({location[0]}, {location[1]}).", is_baud_mode)
        elif command == 'E':
            location[0] += 1
            bbs_print(f"--> You walk East. Coords: ({location[0]}, {location[1]}).", is_baud_mode)
        elif command == 'W':
            location[0] -= 1
            bbs_print(f"--> You walk West. Coords: ({location[0]}, {location[1]}).", is_baud_mode)

        elif command == 'G':
            bbs_print("Are you sure you want to log off? (yes/no): ", is_baud_mode, end='')
            confirm_choice = input().lower()
            if confirm_choice.startswith('y'):
                bbs_print(f"Thanks for calling the system, {user_name}!", is_baud_mode)
                bbs_print("Call back again.", is_baud_mode)
                sys.exit(0)
            else:
                bbs_print("Returning to the main menu.", is_baud_mode)
        
        else:
            bbs_print(f"--> Invalid command '{command}'.", is_baud_mode)

if __name__ == "__main__":
    try:
        main_system()
    except KeyboardInterrupt:
        print("\nProgram terminated by user.")
        sys.exit(0)