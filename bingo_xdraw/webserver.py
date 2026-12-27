"""Read-only web status server for BingoXDraw.

Serves the last withdrawn number (big, front and centre) plus the full game
state on request, for other devices on the same LAN. Stdlib only, so the
single-file PyInstaller build needs no new dependencies.

The server runs in a daemon thread and only ever *reads* a GameState
snapshot — it can never draw, cancel, or otherwise change the game. The
page's language button only changes this page's own text, client-side.

Bind address defaults to 0.0.0.0 (all interfaces, LAN reachable) on port
8000; override with the BINGO_WEB_HOST / BINGO_WEB_PORT environment variables.
On Windows, allow the port through the firewall once (Windows will prompt
when the exe first binds a non-loopback address).
"""

import json
import os
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Optional, Tuple
from urllib.parse import urlparse

from bingo_xdraw.state import GameState

DEFAULT_HOST = "0.0.0.0"
DEFAULT_PORT = 8000

_INDEX_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>BingoXDraw — Last number</title>
<style>
  * { box-sizing: border-box; }
  /* Lock to the visible viewport (dvh tracks mobile browser chrome) so the
     page never scrolls; the number section shrinks to fit instead. */
  body { margin: 0; height: 100dvh; overflow: hidden; display: flex; flex-direction: column;
         container-type: size;
         font-family: system-ui, sans-serif; background: #1e1e1e; color: #f0f0f0; }
  @keyframes draw-flash {
    0% { background: #1b5e20; }
    60% { background: #2e7d32; }
    100% { background: #1e1e1e; }
  }
  body.just-drawn { animation: draw-flash 1s ease-out; }
  header { display: flex; justify-content: space-between; align-items: center;
           padding: clamp(0.5rem, 2svh, 1rem) clamp(0.75rem, 4vw, 1.5rem);
           padding-top: max(clamp(0.5rem, 2svh, 1rem), env(safe-area-inset-top));
           font-size: clamp(1rem, 2.5svh, 1.25rem); }
  #last-number { flex: 1 1 0; min-height: 0; display: flex; align-items: center; justify-content: center;
                 overflow: hidden; white-space: nowrap;
                 /* Initial size only — fitNumber() in JS then measures the
                    actual digits and shrinks until the number fits, so any
                    digit count (e.g. 4897) works on any screen. */
                 font-size: clamp(6rem, min(40vmin, 48vw), 26rem);
                 font-size: clamp(6rem, min(45cqh, 48cqw), 26rem);
                 font-weight: 800; line-height: 1;
                 text-align: center; user-select: none; }
  @keyframes number-pop {
    0% { transform: scale(1.18); }
    100% { transform: scale(1); }
  }
  #last-number.just-drawn { animation: number-pop 0.5s ease-out; }
  #language-switch { margin: 0; padding: clamp(0.4rem, 1.5svh, 0.6rem) clamp(0.75rem, 4vw, 1.2rem);
                     font-size: clamp(0.9rem, 2.5svh, 1.1rem);
                     border-radius: 999px; border: 1px solid #777;
                     background: #2c2c2c; color: #f0f0f0; cursor: pointer; }
  #language-switch:hover { background: #3a3a3a; }
  #status-line { text-align: center; padding: 0 clamp(0.75rem, 4vw, 1rem) clamp(0.5rem, 2svh, 1rem); color: #bbb; }
  details { margin: 0 clamp(0.75rem, 4vw, 1.5rem) clamp(0.5rem, 2svh, 1.5rem);
            border: 1px solid #555; border-radius: 8px;
            padding: clamp(0.5rem, 1.5svh, 0.75rem) clamp(0.75rem, 4vw, 1rem);
            max-height: 30dvh; overflow: auto; }
  summary { cursor: pointer; font-weight: 600; }
  details p { word-break: break-word; overflow-wrap: anywhere; }
</style>
</head>
<body>
<header>
  <span>BingoXDraw</span>
  <button id="language-switch" type="button">Switch to English 🇬🇧</button>
</header>
<div id="last-number">&mdash;</div>
<p id="status-line">A aguardar uma retirada&hellip;</p>
<details>
  <summary id="full-state-label">Estado completo</summary>
  <p id="counts"></p>
  <p><strong id="withdrawn-label">Retirados:</strong> <span id="withdrawn-list"></span></p>
  <p><strong id="available-label">Ainda disponíveis:</strong> <span id="available-list"></span></p>
</details>
<script>
// Page text only — this language switch is purely presentational and never
// touches the desktop app, its announcer, or the game state.
const TEXT = {
  pt: { switchTo: 'Switch to English 🇬🇧', waiting: 'A aguardar uma retirada…',
        status: (w, a) => w + ' retirados · ' + a + ' restantes',
        counts: (w, t) => w + ' / ' + t + ' retirados', fullState: 'Estado completo',
        withdrawn: 'Retirados:', available: 'Ainda disponíveis:',
        noneYet: '(nenhum ainda)', none: '(nenhum)' },
  en: { switchTo: 'Switch to Português 🇵🇹', waiting: 'Waiting for a withdrawal…',
        status: (w, a) => w + ' withdrawn · ' + a + ' remaining',
        counts: (w, t) => w + ' / ' + t + ' withdrawn', fullState: 'Full state',
        withdrawn: 'Withdrawn:', available: 'Still available:',
        noneYet: '(none yet)', none: '(none)' },
};
let pageLang = 'pt';
let lastSeen = undefined;

// Shrink the number's font until its measured width fits the container.
// Height is the cap (line-height: 1), width is the constraint — no fixed
// size or digit-count assumptions, works for "7", "100", "4897", anything.
function fitNumber() {
  const el = document.getElementById('last-number');
  el.style.fontSize = '';
  const maxSize = el.clientHeight;
  if (!maxSize) return;
  let lo = 16, hi = maxSize;
  for (let i = 0; i < 20; i++) {
    const mid = (lo + hi) / 2;
    el.style.fontSize = mid + 'px';
    if (el.scrollWidth <= el.clientWidth) lo = mid; else hi = mid;
  }
  el.style.fontSize = lo + 'px';
}
window.addEventListener('resize', fitNumber);

async function refresh() {
  try {
    const r = await fetch('/api/state');
    if (!r.ok) throw new Error('HTTP ' + r.status);
    const s = await r.json();
    const t = TEXT[pageLang];
    // Flash the background and pop the number only when a draw (or cancel)
    // actually changed the last number — not on the first load or on polls.
    if (lastSeen !== undefined && s.last_withdrawn !== lastSeen) {
      for (const el of [document.body, document.getElementById('last-number')]) {
        el.classList.remove('just-drawn');
        void el.offsetWidth; // restart the CSS animation
        el.classList.add('just-drawn');
      }
    }
    lastSeen = s.last_withdrawn;
    document.getElementById('language-switch').textContent = t.switchTo;
    document.getElementById('full-state-label').textContent = t.fullState;
    document.getElementById('withdrawn-label').textContent = t.withdrawn;
    document.getElementById('available-label').textContent = t.available;
    document.getElementById('last-number').textContent =
      s.last_withdrawn === null ? '—' : s.last_withdrawn;
    document.getElementById('status-line').textContent =
      s.last_withdrawn === null ? t.waiting : t.status(s.withdrawn_count, s.available_count);
    document.getElementById('counts').textContent = t.counts(s.withdrawn_count, s.total_count);
    document.getElementById('withdrawn-list').textContent =
      s.withdrawn_numbers.join(', ') || t.noneYet;
    document.getElementById('available-list').textContent =
      s.bingo_numbers.join(', ') || t.none;
    fitNumber();
  } catch (e) { /* keep last good values; server may be restarting */ }
}
document.getElementById('language-switch').addEventListener('click', () => {
  pageLang = pageLang === 'pt' ? 'en' : 'pt';
  refresh();
});
refresh();
setInterval(refresh, 2000);
</script>
</body>
</html>
"""


def web_config() -> Tuple[str, int]:
    """(host, port) from BINGO_WEB_HOST / BINGO_WEB_PORT, with LAN defaults."""
    host = os.environ.get("BINGO_WEB_HOST", DEFAULT_HOST)
    try:
        port = int(os.environ.get("BINGO_WEB_PORT", DEFAULT_PORT))
    except ValueError:
        port = DEFAULT_PORT
    return host, port


def get_lan_ip() -> str:
    """Best-effort LAN IP for display; '<LAN IP>' if it cannot be determined."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            probe.connect(("8.8.8.8", 80))
            return probe.getsockname()[0]
    except OSError:
        return "<LAN IP>"


class _Handler(BaseHTTPRequestHandler):
    server_version = "BingoXDrawWeb/1.0"
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):  # keep the GUI console quiet
        pass

    def _send(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_json(self, status: int, payload) -> None:
        self._send(status, json.dumps(payload).encode("utf-8"), "application/json; charset=utf-8")

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path == "/":
            self._send(200, _INDEX_HTML.encode("utf-8"), "text/html; charset=utf-8")
        elif path == "/api/state":
            self._send_json(200, self.server.state.snapshot())
        elif path == "/api/last-withdrawn":
            snap = self.server.state.snapshot()
            self._send_json(200, {"last_withdrawn": snap["last_withdrawn"]})
        elif path == "/health":
            self._send_json(200, {"status": "ok"})
        else:
            self._send_json(404, {"error": "not found"})


class BingoHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    # Must stay False: on Windows SO_REUSEADDR would let a second listener
    # bind an already-listening port instead of failing, hiding "port taken".
    allow_reuse_address = False

    def __init__(self, server_address, state: GameState) -> None:
        super().__init__(server_address, _Handler)
        self.state = state


def start_web_server(state: GameState, host: Optional[str] = None,
                     port: Optional[int] = None) -> Optional[BingoHTTPServer]:
    """Start the web server in a daemon thread.

    Returns the server, or None (GUI keeps running) if the address is taken
    or otherwise unavailable.
    """
    if host is None or port is None:
        cfg_host, cfg_port = web_config()
        host = cfg_host if host is None else host
        port = cfg_port if port is None else port
    try:
        server = BingoHTTPServer((host, port), state)
    except OSError as exc:
        print(f"Warning: web server not started on {host}:{port} ({exc}). "
              "The GUI is unaffected.")
        return None
    thread = threading.Thread(target=server.serve_forever, name="bingo-web", daemon=True)
    thread.start()
    actual_port = server.server_address[1]
    print(f"BingoXDraw web status: http://127.0.0.1:{actual_port}/ "
          f"(LAN: http://{get_lan_ip()}:{actual_port}/)")
    return server


def shutdown_web_server(server: Optional[BingoHTTPServer]) -> None:
    if server is not None:
        server.shutdown()
        server.server_close()
