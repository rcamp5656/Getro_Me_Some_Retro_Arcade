document.addEventListener('DOMContentLoaded', () => {
    const canvas = document.getElementById('terminal-canvas');
    const ctx = canvas.getContext('2d');

    // --- Configuration ---
    const FONT_CHAR_WIDTH = 8;
    const FONT_CHAR_HEIGHT = 8;
    const SCREEN_COLS = 40;
    const SCREEN_ROWS = 25;
    const PIXEL_SCALE = 2;

    let PIXEL_ON_COLOR = "#76ff7e";
    const PIXEL_OFF_COLOR = "#000000";
    const API_BASE_URL = `http://${window.location.hostname}:8080`;

    // Set canvas dimensions
    canvas.width = SCREEN_COLS * FONT_CHAR_WIDTH * PIXEL_SCALE;
    canvas.height = SCREEN_ROWS * FONT_CHAR_HEIGHT * PIXEL_SCALE;

    let currentCharset = null;
    let cursorX = 0;
    let cursorY = 0;

    // --- WebSocket Connection ---
    const ws = new WebSocket(`ws://${window.location.host}/ws`);

    ws.onopen = () => {
        console.log("WebSocket connection established.");
    };

    ws.onmessage = async (event) => {
        const command = JSON.parse(event.data);

        switch (command.action) {
            case 'set_charset':
                await loadCharset(command.url);
                break;
            case 'draw_text':
                drawText(command.text);
                break;
            case 'clear_screen':
                clearScreen();
                cursorX = 0;
                cursorY = 0;
                break;
            case 'set_cursor':
                cursorX = command.x;
                cursorY = command.y;
                break;
        }
    };

    ws.onclose = () => {
        console.log("WebSocket connection closed.");
    };

    ws.onerror = (error) => {
        console.error("WebSocket error:", error);
    };

    // --- Drawing Functions ---
    async function loadCharset(urlPath) {
        try {
            const response = await fetch(`${API_BASE_URL}${urlPath}`);
            if (!response.ok) throw new Error(`HTTP error! Status: ${response.status}`);
            const data = await response.json();
            currentCharset = data.characters;
            PIXEL_ON_COLOR = data.color;
            console.log(`Charset loaded from ${urlPath}`);
            clearScreen();
        } catch (error) {
            console.error("Failed to load charset:", error);
        }
    }

    function clearScreen() {
        ctx.fillStyle = PIXEL_OFF_COLOR;
        ctx.fillRect(0, 0, canvas.width, canvas.height);
    }

    function drawText(text) {
        if (!currentCharset) {
            console.warn("Cannot draw text: No character set loaded.");
            return;
        }

        for (const char of text) {
            if (char === '\n') {
                cursorY++;
                cursorX = 0;
                continue;
            }

            const charCode = char.charCodeAt(0);
            const bitmap = currentCharset[charCode];

            if (bitmap) {
                for (let row = 0; row < FONT_CHAR_HEIGHT; row++) {
                    const byte = bitmap[row];
                    for (let col = 0; col < FONT_CHAR_WIDTH; col++) {
                        if (byte & (128 >> col)) {
                            ctx.fillStyle = PIXEL_ON_COLOR;
                            const drawX = (cursorX * FONT_CHAR_WIDTH + col) * PIXEL_SCALE;
                            const drawY = (cursorY * FONT_CHAR_HEIGHT + row) * PIXEL_SCALE;
                            ctx.fillRect(drawX, drawY, PIXEL_SCALE, PIXEL_SCALE);
                        }
                    }
                }
            }
            cursorX++;
            if (cursorX >= SCREEN_COLS) {
                cursorX = 0;
                cursorY++;
            }
        }
    }

    // --- Keyboard Input Handling ---
    window.addEventListener('keydown', (e) => {
        if (ws.readyState === WebSocket.OPEN) {
            ws.send(e.key);
        }
    });
});