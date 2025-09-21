# C:\Atari_BBS\utils\games_config.py
# This is the central, authoritative database for all games on the BBS.

GAMES_CONFIG = [
    {
        'key': 'text_adventure',
        'name': 'Text Adventure',
        'players_needed': 1,
        'description': 'A classic single-player text adventure. Explore a mysterious cavern, find items, solve puzzles, and uncover the secret of the Amulet of ATASCII.',
        'module': 'text_adventure'
    },
    {
        'key': 'wheel_of_fortune',
        'name': 'Wheel of Fortune',
        'players_needed': 6,
        'description': 'Solve word puzzles against friends or bots in this classic game show. Spin the wheel, buy a vowel, but don\'t go BANKRUPT!',
        'module': 'wheel_of_fortune'
    },
    {
        'key': 'jeopardy',
        'name': 'Jeopardy!',
        'players_needed': 6,
        'description': 'The classic game of answers and questions. Compete to show your knowledge. Features a Final Jeopardy round.',
        'module': 'jeopardy'
    },
    {
        'key': 'ringo_bingo',
        'name': 'Ringo Bingo',
        'players_needed': 4,
        'description': 'A multiplayer-only game of chance! Daub your cards as the caller announces numbers. First to get BINGO wins!',
        'module': 'ringo_bingo'
    },
    {
        'key': 'dunk_the_sysop',
        'name': 'Dunk The Sysop',
        'players_needed': 4,
        'description': 'A multiplayer-only carnival game. Take turns throwing balls at a target to dunk a randomly chosen SysOp.',
        'module': 'dunk_the_sysop'
    },
    {
        'key': 'cypher_wars',
        'name': 'Cypher Wars',
        'players_needed': 1,
        'description': 'A single-player code-breaking challenge. Decode encrypted phrases to prove you are a master hacker.',
        'module': 'cypher_wars'
    },
    {
        'key': 'galaxy',
        'name': 'ATASCII Galaxy',
        'players_needed': 4,
        'description': 'A 4-player cooperative starship adventure. Take on the roles of Captain, Engineer, Tactical, or Science officer.',
        'module': 'galaxy'
    },
    {
        'key': 'derelict',
        'name': 'Electric Boogaloo',
        'players_needed': 2,
        'description': 'A 2-player cooperative puzzle game. Work together to escape a haunted 80s music studio.',
        'module': 'derelict'
    },
    {
        'key': 'labyrinth',
        'name': 'Labyrinth of Logic',
        'players_needed': 4,
        'description': 'A 4-player co-op puzzle game. Assume unique roles to navigate a digital labyrinth and stabilize the Logic Core.',
        'module': 'labyrinth'
    },
    {
        'key': 'worldwar',
        'name': 'Beat Street: Turf War',
        'players_needed': 4,
        'description': 'A 4-player competitive strategy game of global domination. Control your crew, battle rivals, and tag turf.',
        'module': 'worldwar'
    },
    {
        'key': 'chrono',
        'name': 'Chrono-Traders',
        'players_needed': 4,
        'description': 'A 4-player competitive market game. Travel through time, buy low in one era and sell high in another.',
        'module': 'chrono'
    },
    {
        'key': 'cyberfunk',
        'name': 'Cyberfunk 2085',
        'players_needed': 4,
        'description': 'A 4-player competitive corporate wargame. Hire agents and execute hostile takeovers to achieve a monopoly.',
        'module': 'cyberfunk'
    },
    {
        'key': 'leviathan',
        'name': 'Breakin\' Battles: Alliance',
        'players_needed': 4,
        'description': 'A 4-player competitive breakdance battle with a full alliance system.',
        'module': 'leviathan'
    },
    {
        'key': 'prowrestling',
        'name': 'Breakin\' Battles: Royale',
        'players_needed': 4,
        'description': 'A 4-player competitive breakdance battle with a deep combo system. An earlier version of the game.',
        'module': 'prowrestling'
    },
]