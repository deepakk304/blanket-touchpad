# Blanket Touchpad

> Control your Windows laptop from your phone's browser over local Wi-Fi—keep your hands warm under the blanket.

![Python](https://img.shields.io/badge/Python-3.10%2B-blue)
![Platform](https://img.shields.io/badge/Platform-Windows-0078D6)
![Dependencies](https://img.shields.io/badge/Dependencies-Zero-brightgreen)
![License](https://img.shields.io/badge/License-MIT-lightgrey)

**Blanket Touchpad** turns any smartphone into a low-latency wireless touchpad and keyboard for your Windows PC. No phone app to install, no `pip install`, and no external packages—just pure Python standard library + Win32 `SendInput`.

## Features

- **Zero dependencies**: Runs out of the box with Python 3.10+ on Windows.
- **No phone app required**: Works directly in Safari or Chrome on iOS and Android.
- **Low-latency WebSockets**: Custom RFC 6455 WebSocket server with `TCP_NODELAY` and sub-pixel delta accumulation for smooth cursor movement.
- **OLED dark mode UI**: Easy on the eyes in a dark room or under a blanket.
- **Full gesture support**: Move, tap-to-click, double-tap & hold to drag, two-finger scroll, and two-finger right-click.
- **Phone keyboard & quick keys**: Type Unicode text directly, plus quick buttons for `Esc`, `Tab`, `Enter`, `Win`, `Alt+Tab`, arrow keys, and media/volume controls.
- **PIN protection**: Generates a random 4-digit PIN on startup (embedded in the URL) so others on the same Wi-Fi can't hijack your cursor.

## Quick Start

1. **Clone the repository**
   ```bash
   git clone https://github.com/<deepakk304>/blanket-touchpad.git
   cd blanket-touchpad
   ```

2. **Start the server**
   Double-click `start.bat`, or run:
   ```bash
   python server.py
   ```
   > If **Windows Defender Firewall** prompts on first run, allow Python on **Private networks** so your phone can connect.

3. **Open on your phone**
   Make sure your phone and laptop are on the **same Wi-Fi network**, then open the URL printed in the terminal (for example, `http://192.168.1.42:8765/?pin=1234`).

## Gestures & Controls

| Gesture / Control | Action |
| --- | --- |
| **1-finger drag** | Move cursor |
| **1-finger tap** | Left click |
| **Double-tap & hold** | Click and drag |
| **Drag** button | Toggle drag lock |
| **2-finger tap** | Right click |
| **2-finger drag** | Scroll (vertical & horizontal) |
| **3-finger swipe L/R** | Switch open windows (`Alt+Tab`) or virtual desktops (`Ctrl+Win+←/→`) |
| **3-finger swipe Up / Down** | Task View (`Win+Tab`) / Show Desktop (`Win+D`) |
| **Left / Mid / Right** buttons | Press, hold, or click mouse buttons |
| **Keyboard** button | Type from your phone + sticky `Ctrl`/`Alt` & quick keys |
| **⚙ Settings** | Cursor speed, scroll speed, natural scroll, and 3-finger L/R mode |

## CLI Options

```bash
python server.py --port 8765          # Custom port (default: 8765)
python server.py --pin 1234           # Use a fixed 4-digit PIN
python server.py --no-pin             # Disable PIN authentication
python server.py --host 0.0.0.0       # Custom bind address
```

## Project Structure

```text
blanket-touchpad/
├── input_win32.py       # Win32 SendInput mouse & keyboard controller (ctypes)
├── server.py            # Pure-Python HTTP + RFC 6455 WebSocket server
├── static/
│   └── index.html       # Mobile-first dark-mode touchpad & keyboard web app
├── start.bat            # Double-click launcher for Windows
├── LICENSE              # MIT License
└── README.md
```

## License

MIT — see [LICENSE](LICENSE) for details.
