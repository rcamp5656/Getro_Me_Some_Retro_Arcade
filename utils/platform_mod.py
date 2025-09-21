# C:\Atari_BBS\utils\platform_mod.py (Complete)

from collections import defaultdict
import json
from pathlib import Path

# --- Helper function to load character sets from JSON ---
def load_character_set(file_path, key_name, char_key, decimal_key, default_char=None):
    """
    Loads a character set from a JSON file.
    
    Args:
        file_path (Path): The path to the JSON file.
        key_name (str): The top-level key in the JSON for the character set.
        char_key (str): The key for the character string (e.g., 'character', 'petscii_char').
        decimal_key (str): The key for the decimal value (e.g., 'decimal', 'dec').
        default_char (str, optional): A default character to use if one is missing.
        
    Returns:
        tuple: A tuple containing the char_to_code and code_to_char dictionaries.
    """
    char_to_code = defaultdict(int)
    code_to_char = defaultdict(str)
    
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
            character_list = data.get(key_name, {}).get('characters', [])
            if not character_list:
                # Handle PETSCII specific structure
                character_list = data.get(key_name, [])

        for item in character_list:
            decimal_value = item.get(decimal_key)
            char_string = item.get(char_key)
            
            if decimal_value is not None:
                # Use a try-except block to handle cases where char_string is None
                try:
                    # Some characters might not be renderable, so use a placeholder
                    char = char_string if char_string is not None else default_char
                    if char is not None:
                        char_to_code[char] = decimal_value
                        code_to_char[decimal_value] = char
                except TypeError:
                    continue # Skip if a character is not a string
            
    except Exception as e:
        print(f"FATAL: Error loading character set from '{file_path}': {e}")
        # Return empty dicts on failure
        return defaultdict(int), defaultdict(str)

    return char_to_code, code_to_char

# --- Load the ATASCII, Atari ST, and PETSCII tables from JSON files ---
ATASCII_CONFIG_PATH = Path(__file__).parent / 'atascii_table_mod.json'
ATARI_ST_CONFIG_PATH = Path(__file__).parent / 'atari_st_table.json'
PETASCII_CONFIG_PATH = Path(__file__).parent / 'petascii_table.json'

ATASCII_CHAR_TO_CODE, ATASCII_CODE_TO_CHAR = load_character_set(
    ATASCII_CONFIG_PATH, 'atascii_character_set', 'character', 'dec')

ATARI_ST_CHAR_TO_CODE, ATARI_ST_CODE_TO_CHAR = load_character_set(
    ATARI_ST_CONFIG_PATH, 'atari_st_character_set', 'character', 'decimal', default_char=' ')
    
PETASCII_CHAR_TO_CODE, PETASCII_CODE_TO_CHAR = load_character_set(
    PETASCII_CONFIG_PATH, 'character_set', 'petscii_char', 'dec', default_char=' ')

# --- Apple II, Amiga, C128, ZX Spectrum, and MSX specific character sets ---
AMIGA_CHAR_TO_CODE = {chr(i): i for i in range(256)}
AMIGA_CODE_TO_CHAR = {i: chr(i) for i in range(256)}

C128_CHAR_TO_CODE = {chr(i): i for i in range(256)}
C128_CODE_TO_CHAR = {i: chr(i) for i in range(256)}

# The ZX Spectrum character set is unique and often requires a custom font
ZX_SPECTRUM_CHAR_TO_CODE = {
    ' ': 32, '!': 33, '"': 34, '#': 35, '$': 36, '%': 37, '&': 38, "'": 39,
    '(': 40, ')': 41, '*': 42, '+': 43, ',': 44, '-': 45, '.': 46, '/': 47,
    '0': 48, '1': 49, '2': 50, '3': 51, '4': 52, '5': 53, '6': 54, '7': 55,
    '8': 56, '9': 57, ':': 58, ';': 59, '<': 60, '=': 61, '>': 62, '?': 63,
    '@': 64, 'A': 65, 'B': 66, 'C': 67, 'D': 68, 'E': 69, 'F': 70, 'G': 71,
    'H': 72, 'I': 73, 'J': 74, 'K': 75, 'L': 76, 'M': 77, 'N': 78, 'O': 79,
    'P': 80, 'Q': 81, 'R': 82, 'S': 83, 'T': 84, 'U': 85, 'V': 86, 'W': 87,
    'X': 88, 'Y': 89, 'Z': 90, '[': 91, '\\': 92, ']': 93, '^': 94, '_': 95,
    # Many ZX Spectrum characters are block graphics and not standard ASCII
}
ZX_SPECTRUM_CODE_TO_CHAR = {v: k for k, v in ZX_SPECTRUM_CHAR_TO_CODE.items()}

# MSX character set is a superset of ASCII with graphical characters.
MSX_CHAR_TO_CODE = {chr(i): i for i in range(256)}
MSX_CODE_TO_CHAR = {i: chr(i) for i in range(256)}

# --- PLATFORM CONFIGURATION ---
PLATFORM_CONFIG = {
    'atascii': {
        'description': 'Atari 8-bit (ATASCII) via SyncTERM.',
        'char_to_code': ATASCII_CHAR_TO_CODE,
        'code_to_char': ATASCII_CODE_TO_CHAR,
        'control_codes': {
            'clear_screen': 125, 'inverse_on': 28, 'inverse_off': 29,
            'eol_byte': 155, 'cr_byte': 13, 'backspace_byte': 126
        },
        'extensions': {'.bas', '.bin', '.xex', '.atr', '.cas', '.txt'}
    },
    'ansi': {
        'description': 'A standard ANSI terminal emulator.',
        'char_to_code': {chr(i): i for i in range(256)},
        'code_to_char': {i: chr(i) for i in range(256)},
        'control_codes': {
            'clear_screen': '\x1b[2J\x1b[H', 'inverse_on': '\x1b[7m', 'inverse_off': '\x1b[0m',
            'eol_byte': b'\n', 'cr_byte': b'\r', 'backspace_byte': b'\x08'
        }
    },
    'atari_st': {
        'description': 'Atari ST, STE, Falcon, and TT series.',
        'char_to_code': ATARI_ST_CHAR_TO_CODE,
        'code_to_char': ATARI_ST_CODE_TO_CHAR,
        'control_codes': {
            'clear_screen': 12, 'cr_byte': 13, 'backspace_byte': 8, 'tab_byte': 9
        },
        'extensions': {'.st', '.stx', '.msa', '.zip', '.prg', '.tos'}
    },
    'amiga': {
        'description': 'Commodore Amiga (A500, A1200, A4000).',
        'char_to_code': AMIGA_CHAR_TO_CODE,
        'code_to_char': AMIGA_CODE_TO_CHAR,
        'control_codes': {
            'clear_screen': 12, 'cr_byte': 13, 'backspace_byte': 8
        },
        'extensions': {'.adf', '.ipf', '.dms', '.lha', '.zip', '.exe'}
    },
    'c64': {
        'description': 'Commodore 64 and 128 computers.',
        'char_to_code': PETASCII_CHAR_TO_CODE,
        'code_to_char': PETASCII_CODE_TO_CHAR,
        'control_codes': {
            'clear_screen': 147, 'inverse_on': 18, 'inverse_off': 146,
            'eol_byte': 13, 'cr_byte': 13, 'backspace_byte': 20
        },
        'extensions': {'.d64', '.g64', '.t64', '.prg', '.crt', '.sid'}
    },
    'c128': {
        'description': 'Commodore 128 (80-column VDC).',
        'char_to_code': C128_CHAR_TO_CODE,
        'code_to_char': C128_CODE_TO_CHAR,
        'control_codes': {
            'clear_screen': 12, 'cr_byte': 13, 'backspace_byte': 8
        },
        'extensions': {'.d64', '.g64', '.t64', '.prg', '.crt', '.sid'}
    },
    'zx_spectrum': {
        'description': 'Sinclair ZX Spectrum.',
        'char_to_code': ZX_SPECTRUM_CHAR_TO_CODE,
        'code_to_char': ZX_SPECTRUM_CODE_TO_CHAR,
        'control_codes': {
            'clear_screen': 12, 'cr_byte': 13, 'backspace_byte': 8
        },
        'extensions': {'.tzx', '.tap', '.dsk', '.trd', '.scl', '.z80'}
    },
    'msx': {
        'description': 'MSX Computers.',
        'char_to_code': MSX_CHAR_TO_CODE,
        'code_to_char': MSX_CODE_TO_CHAR,
        'control_codes': {
            'clear_screen': 12, 'cr_byte': 13, 'backspace_byte': 8
        },
        'extensions': {'.rom', '.dsk', '.cas', '.zip'}
    },
    'dos': {
        'description': 'MS-DOS and PC-DOS based computers.',
        'extensions': {'.exe', '.com', '.bat', '.zip', '.arc', '.txt'}
    },
    'apple2': {
        'description': 'Apple II, IIe, and IIc computers.',
        'char_to_code': APPLE2_CHAR_TO_CODE,
        'code_to_char': APPLE2_CODE_TO_CHAR,
        'control_codes': {
            'clear_screen': 12, 'inverse_on': 22, 'inverse_off': 25,
            'eol_byte': 13, 'cr_byte': 13, 'backspace_byte': 8
        },
        'extensions': {'.dsk', '.do', '.po', '.2mg', '.bin', '.bas'}
    },
}