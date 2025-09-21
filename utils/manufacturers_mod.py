# C:\Atari_BBS\utils\manufacturers_mod.py

from collections import defaultdict
import json
from pathlib import Path

def load_character_set(manufacturer, model):
    """
    Loads a character set from a JSON file based on manufacturer and model.
    The JSON file is expected to be located at
    'C:\Atari_BBS\charsets\{manufacturer}\{model}.json'.
    
    Args:
        manufacturer (str): The name of the manufacturer.
        model (str): The name of the machine model.
        
    Returns:
        tuple: A tuple containing the char_to_code and code_to_char dictionaries,
               or empty dictionaries if the file is not found.
    """
    # Standardize filenames to lowercase with underscores
    manufacturer_dir = manufacturer.replace(' ', '_').lower()
    model_file = model.replace(' ', '_').replace('-', '_').lower()

    file_path = Path(__file__).parent / 'charsets' / manufacturer_dir / f'{model_file}.json'
    char_to_code = defaultdict(int)
    code_to_char = defaultdict(str)

    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
            char_list = data.get('characters', [])
            
            for item in char_list:
                decimal_value = item.get('decimal')
                char_string = item.get('character')
                if decimal_value is not None and char_string is not None:
                    char_to_code[char_string] = decimal_value
                    code_to_char[decimal_value] = char_string

    except FileNotFoundError:
        print(f"Warning: Character set file not found for {manufacturer} {model} at {file_path}")
    except json.JSONDecodeError:
        print(f"Error: Invalid JSON format for {manufacturer} {model} character set.")
    except Exception as e:
        print(f"An unexpected error occurred while loading {manufacturer} {model}: {e}")

    return char_to_code, code_to_char

# --- MANUFACTURER AND MODEL CONFIGURATION ---

MANUFACTURERS_CONFIG = {
    'Atari': {
        'description': 'Atari Computers and Consoles',
        'models': {
            '8-bit': {
                'description': 'Atari 8-bit computers (ATASCII)',
                'control_codes': {'clear_screen': 125, 'inverse_on': 28, 'inverse_off': 29},
                'extensions': {'.bas', '.bin', '.xex', '.atr', '.cas', '.txt'}
            },
            'ST': {
                'description': 'ST, STE, Falcon, TT',
                'control_codes': {'clear_screen': 12, 'cr_byte': 13, 'backspace_byte': 8},
                'extensions': {'.st', '.stx', '.msa', '.zip', '.prg', '.tos'}
            },
            'Lynx': {
                'description': 'Atari Lynx Handheld Console',
                'control_codes': {'clear_screen': 12, 'cr_byte': 13, 'backspace_byte': 8},
                'extensions': {'.lnx', '.zip'}
            },
            'Jaguar': {
                'description': 'Atari Jaguar Console',
                'control_codes': {'clear_screen': 12, 'cr_byte': 13, 'backspace_byte': 8},
                'extensions': {'.jag', '.j64', '.abs'}
            }
        }
    },
    'Commodore': {
        'description': 'Commodore Computers and Consoles',
        'models': {
            'PET': {
                'description': 'Commodore PET computers',
                'control_codes': {'clear_screen': 147, 'inverse_on': 18, 'inverse_off': 146},
                'extensions': {'.prg', '.seq', '.d64'}
            },
            'C64': {
                'description': 'C64 and C128 (40-column)',
                'control_codes': {'clear_screen': 147, 'inverse_on': 18, 'inverse_off': 146},
                'extensions': {'.d64', '.g64', '.t64', '.prg', '.crt', '.sid'}
            },
            'C128': {
                'description': 'Commodore 128 (80-column VDC)',
                'control_codes': {'clear_screen': 12, 'cr_byte': 13, 'backspace_byte': 8},
                'extensions': {'.d64', '.g64', '.t64', '.prg', '.crt', '.sid'}
            },
            'Amiga': {
                'description': 'A500, A1200, etc.',
                'control_codes': {'clear_screen': 12, 'cr_byte': 13, 'backspace_byte': 8},
                'extensions': {'.adf', '.ipf', '.dms', '.lha', '.zip', '.exe'}
            },
            'VIC-20': {
                'description': 'Commodore VIC-20',
                'control_codes': {'clear_screen': 147, 'inverse_on': 18, 'inverse_off': 146},
                'extensions': {'.prg', '.d64', '.t64'}
            },
            'Amiga CD32': {
                'description': 'Commodore Amiga CD32',
                'control_codes': {'clear_screen': 12, 'cr_byte': 13, 'backspace_byte': 8},
                'extensions': {'.iso', '.cue', '.ccd'}
            }
        }
    },
    'Coleco': {
        'description': 'Coleco Computers and Consoles',
        'models': {
            'ColecoVision': {
                'description': 'ColecoVision game console',
                'control_codes': {'clear_screen': 12, 'cr_byte': 13, 'backspace_byte': 8},
                'extensions': {'.col', '.rom', '.bin', '.zip'}
            },
            'ADAM': {
                'description': 'Coleco Adam computer',
                'control_codes': {'clear_screen': 12, 'cr_byte': 13, 'backspace_byte': 8},
                'extensions': {'.dsk', '.ddp', '.zip'}
            }
        }
    },
    'Nintendo': {
        'description': 'Nintendo Consoles and Handhelds',
        'models': {
            'NES': {
                'description': 'Nintendo Entertainment System',
                'control_codes': {'clear_screen': 12, 'cr_byte': 13, 'backspace_byte': 8},
                'extensions': {'.nes', '.zip'}
            },
            'Game Boy': {
                'description': 'Game Boy and Game Boy Color',
                'control_codes': {'clear_screen': 12, 'cr_byte': 13, 'backspace_byte': 8},
                'extensions': {'.gb', '.gbc', '.sgb'}
            }
        }
    },
    'Sega': {
        'description': 'Sega Consoles',
        'models': {
            'Master System': {
                'description': 'Sega Master System',
                'control_codes': {'clear_screen': 12, 'cr_byte': 13, 'backspace_byte': 8},
                'extensions': {'.sms', '.zip'}
            },
            'Genesis': {
                'description': 'Sega Genesis / Mega Drive',
                'control_codes': {'clear_screen': 12, 'cr_byte': 13, 'backspace_byte': 8},
                'extensions': {'.gen', '.md', '.bin', '.zip'}
            }
        }
    },
    'Various': {
        'description': 'Other Computer and Console Systems',
        'models': {
            'ANSI': {
                'description': 'Standard ANSI terminal emulator',
                'control_codes': {'clear_screen': '\x1b[2J\x1b[H', 'inverse_on': '\x1b[7m'}
            },
            'Apple II': {
                'description': 'Apple II, IIe, and IIc computers',
                'control_codes': {'clear_screen': 12, 'inverse_on': 22, 'inverse_off': 25},
                'extensions': {'.dsk', '.do', '.po', '.2mg', '.bin', '.bas'}
            },
            'DOS': {
                'description': 'MS-DOS and PC-DOS based computers',
                'extensions': {'.exe', '.com', '.bat', '.zip', '.arc', '.txt'}
            },
            'MSX': {
                'description': 'MSX Computers',
                'control_codes': {'clear_screen': 12, 'cr_byte': 13, 'backspace_byte': 8},
                'extensions': {'.rom', '.dsk', '.cas', '.zip'}
            },
            'ZX Spectrum': {
                'description': 'Sinclair ZX Spectrum',
                'control_codes': {'clear_screen': 12, 'cr_byte': 13, 'backspace_byte': 8},
                'extensions': {'.tzx', '.tap', '.dsk', '.trd', '.scl', '.z80'}
            },
            'Intellivision': {
                'description': 'Mattel Intellivision Console',
                'control_codes': {'clear_screen': 12, 'cr_byte': 13, 'backspace_byte': 8},
                'extensions': {'.int', '.rom'}
            }
        }
    }
}