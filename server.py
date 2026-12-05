"""Pure-Python HTTP + RFC 6455 WebSocket server for Blanket Touchpad."""

import argparse
import base64
import hashlib
import http.server
import json
import os
import secrets
import socket
import socketserver
import struct
import urllib.parse

import input_win32

WS_MAGIC = b"258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")


def get_lan_ip() -> str:
    """Return the local LAN IPv4 address of this machine."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
    except OSError:
        try:
            return socket.gethostbyname(socket.gethostname())
        except OSError:
            return "127.0.0.1"


def _recv_exact(sock: socket.socket, n: int) -> bytes | None:
    buf = bytearray()
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if not chunk:
            return None
        buf.extend(chunk)
    return bytes(buf)


def ws_recv_frame(sock: socket.socket) -> tuple[int, bytes] | None:
    """Read one WebSocket frame; returns (opcode, payload) or None on EOF."""
    header = _recv_exact(sock, 2)
    if header is None:
        return None
    b1, b2 = header[0], header[1]
    opcode = b1 & 0x0F
    masked = (b2 & 0x80) != 0
    length = b2 & 0x7F

    if length == 126:
        ext = _recv_exact(sock, 2)
        if ext is None:
            return None
        length = struct.unpack("!H", ext)[0]
    elif length == 127:
        ext = _recv_exact(sock, 8)
        if ext is None:
            return None
        length = struct.unpack("!Q", ext)[0]

    mask_key = b""
    if masked:
        mask_key = _recv_exact(sock, 4)
        if mask_key is None:
            return None

    payload = _recv_exact(sock, length) if length > 0 else b""
    if payload is None:
        return None

    if masked and length > 0:
        payload = bytes(b ^ mask_key[i % 4] for i, b in enumerate(payload))

    return opcode, payload


def ws_send_frame(sock: socket.socket, opcode: int, payload: bytes = b"") -> None:
    """Send an unmasked server-to-client WebSocket frame."""
    header = bytearray([0x80 | (opcode & 0x0F)])
    length = len(payload)
    if length < 126:
        header.append(length)
    elif length < 65536:
        header.append(126)
        header.extend(struct.pack("!H", length))
    else:
        header.append(127)
        header.extend(struct.pack("!Q", length))
    sock.sendall(bytes(header) + payload)


class TouchpadServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, server_address, RequestHandlerClass, pin: str | None):
        self.pin = pin
        super().__init__(server_address, RequestHandlerClass)


class TouchpadHandler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, format: str, *args) -> None:
        # Keep terminal output clean; only log errors or connections explicitly
        pass

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/ws":
            self._handle_websocket(parsed)
            return

        if parsed.path == "/" or parsed.path == "/index.html":
            index_path = os.path.join(STATIC_DIR, "index.html")
            try:
                with open(index_path, "rb") as f:
                    body = f.read()
            except OSError:
                self.send_error(404, "index.html not found")
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
            return

        if parsed.path == "/health":
            body = json.dumps({"ok": True, "pinRequired": bool(self.server.pin)}).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        self.send_error(404, "Not Found")

    def _handle_websocket(self, parsed: urllib.parse.ParseResult) -> None:
        params = urllib.parse.parse_qs(parsed.query)
        provided_pin = params.get("pin", [""])[0]
        if self.server.pin and provided_pin != self.server.pin:
            body = b"Invalid PIN"
            self.send_response(403)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        ws_key = self.headers.get("Sec-WebSocket-Key")
        if not ws_key:
            self.send_error(400, "Missing Sec-WebSocket-Key")
            return

        accept = base64.b64encode(
            hashlib.sha1(ws_key.strip().encode("ascii") + WS_MAGIC).digest()
        ).decode("ascii")

        self.send_response(101, "Switching Protocols")
        self.send_header("Upgrade", "websocket")
        self.send_header("Connection", "Upgrade")
        self.send_header("Sec-WebSocket-Accept", accept)
        self.end_headers()

        sock: socket.socket = self.connection
        try:
            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        except OSError:
            pass

        client_ip = self.client_address[0]
        print(f"[+] Phone connected from {client_ip}")

        # Accumulate sub-pixel deltas so slow finger movement stays smooth
        rem_x = 0.0
        rem_y = 0.0
        held_keys: set[str] = set()
        held_buttons: set[str] = set()

        try:
            while True:
                frame = ws_recv_frame(sock)
                if frame is None:
                    break
                opcode, payload = frame

                if opcode == 0x8:  # Close
                    ws_send_frame(sock, 0x8)
                    break
                if opcode == 0x9:  # Ping
                    ws_send_frame(sock, 0xA, payload)
                    continue
                if opcode != 0x1:  # Only handle text frames
                    continue

                try:
                    msg = json.loads(payload.decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError):
                    continue

                t = msg.get("t")
                if t == "move":
                    rem_x += float(msg.get("dx", 0.0))
                    rem_y += float(msg.get("dy", 0.0))
                    ix = int(rem_x)
                    iy = int(rem_y)
                    if ix != 0 or iy != 0:
                        rem_x -= ix
                        rem_y -= iy
                        input_win32.move_mouse(ix, iy)
                elif t == "click":
                    btn = str(msg.get("btn", "left"))
                    act = str(msg.get("act", "click"))
                    if act == "down":
                        held_buttons.add(btn)
                    elif act == "up":
                        held_buttons.discard(btn)
                    input_win32.mouse_button(btn, act)
                elif t == "scroll":
                    dx = int(msg.get("dx", 0))
                    dy = int(msg.get("dy", 0))
                    input_win32.scroll_mouse(dx=dx, dy=dy)
                elif t == "text":
                    text = str(msg.get("text", ""))
                    input_win32.send_text(text)
                elif t == "key":
                    key = str(msg.get("key", ""))
                    mods = msg.get("mods")
                    if not isinstance(mods, list):
                        mods = []
                    input_win32.press_key(key, [str(m) for m in mods])
                elif t == "keydown":
                    key = str(msg.get("key", ""))
                    if key:
                        held_keys.add(key)
                        input_win32.key_down(key)
                elif t == "keyup":
                    key = str(msg.get("key", ""))
                    if key:
                        held_keys.discard(key)
                        input_win32.key_up(key)
                elif t == "ping":
                    ws_send_frame(sock, 0x1, b'{"t":"pong"}')
        except (ConnectionResetError, BrokenPipeError, OSError):
            pass
        finally:
            for k in list(held_keys):
                input_win32.key_up(k)
            for b in list(held_buttons):
                input_win32.mouse_button(b, "up")
            print(f"[-] Phone disconnected ({client_ip})")


def main() -> None:
    parser = argparse.ArgumentParser(description="Blanket Touchpad server")
    parser.add_argument("--host", default="0.0.0.0", help="Bind address (default: 0.0.0.0)")
    parser.add_argument("--port", type=int, default=8765, help="Port (default: 8765)")
    parser.add_argument("--pin", default=None, help="4-digit PIN (default: random)")
    parser.add_argument("--no-pin", action="store_true", help="Disable PIN authentication")
    args = parser.parse_args()

    pin = None if args.no_pin else (args.pin or f"{secrets.randbelow(10000):04d}")
    lan_ip = get_lan_ip()
    url = f"http://{lan_ip}:{args.port}/"
    if pin:
        url_with_pin = f"{url}?pin={pin}"
    else:
        url_with_pin = url

    server = TouchpadServer((args.host, args.port), TouchpadHandler, pin=pin)

    print("=" * 56)
    print("  Blanket Touchpad is running!")
    print(f"  Open on your phone (same Wi-Fi): {url_with_pin}")
    if pin:
        print(f"  PIN: {pin}")
    print("  Press Ctrl+C to stop.")
    print("=" * 56)

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down...")
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    main()
