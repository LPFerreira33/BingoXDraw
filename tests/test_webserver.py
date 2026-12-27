"""Integration tests for the read-only web status server."""

import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from bingo_xdraw.state import GameState
from bingo_xdraw.webserver import shutdown_web_server, start_web_server, web_config


def _get(url: str):
    with urllib.request.urlopen(url, timeout=5) as response:
        return response.status, response.read().decode("utf-8")


@pytest.fixture
def server():
    state = GameState([1, 2, 3], [])
    httpd = start_web_server(state, host="127.0.0.1", port=0)
    assert httpd is not None
    base = f"http://127.0.0.1:{httpd.server_address[1]}"
    try:
        yield state, base
    finally:
        shutdown_web_server(httpd)


def test_api_state_reflects_draws(server):
    state, base = server
    status, body = _get(f"{base}/api/state")
    assert status == 200
    assert json.loads(body)["last_withdrawn"] is None

    drawn = state.withdraw()
    status, body = _get(f"{base}/api/last-withdrawn")
    assert status == 200
    assert json.loads(body)["last_withdrawn"] == drawn

    status, body = _get(f"{base}/api/state")
    snap = json.loads(body)
    assert snap["withdrawn_numbers"] == [drawn]
    assert snap["available_count"] == 2
    assert snap["total_count"] == 3


def test_api_state_after_cancel(server):
    state, base = server
    state.withdraw()
    state.cancel_withdraw()
    _, body = _get(f"{base}/api/state")
    assert json.loads(body)["last_withdrawn"] is None


def test_index_page_has_big_number_and_full_state(server):
    _, base = server
    status, body = _get(f"{base}/")
    assert status == 200
    assert 'id="last-number"' in body
    assert "clamp(" in body  # large, viewport-filling type
    assert "<details>" in body  # full state behind a collapsible section
    assert "/api/state" in body
    assert "@keyframes draw-flash" in body  # background flash on a new draw
    assert 'id="language-switch"' in body
    # Fluid phone fit: visible-viewport lock, container-relative number size,
    # and internal scroll for the full-state section (no page scroll)
    assert "height: 100dvh" in body
    assert "container-type: size" in body
    assert "min(45cqh, 48cqw)" in body  # width-constrained too, so "100" fits narrow phones
    assert "function fitNumber" in body  # JS measures actual digits and shrinks to fit
    assert "scrollWidth" in body
    assert "overflow: hidden" in body
    assert "max-height: 30dvh" in body
    # Button sits inside the header, on the right (space-between flex row)
    assert body.index("<header>") < body.index('id="language-switch"') < body.index('id="last-number"')


def test_unknown_path_is_404_json(server):
    _, base = server
    with pytest.raises(urllib.error.HTTPError) as excinfo:
        _get(f"{base}/nope")
    assert excinfo.value.code == 404


def test_language_switch_button_is_client_side_only(server):
    _, base = server
    _, html = _get(f"{base}/")
    assert 'id="language-switch"' in html
    assert "/api/voice-language" not in html  # no server-side toggle
    assert "Switch to English" in html  # starts in Portuguese, offers English


def test_server_is_read_only(server):
    _, base = server
    for path in ("/api/voice-language", "/api/withdraw", "/api/state"):
        req = urllib.request.Request(f"{base}{path}", method="POST")
        with pytest.raises(urllib.error.HTTPError) as excinfo:
            urllib.request.urlopen(req, timeout=5)
        assert excinfo.value.code == 501 or excinfo.value.code == 404


def test_health_endpoint(server):
    _, base = server
    status, body = _get(f"{base}/health")
    assert status == 200
    assert json.loads(body) == {"status": "ok"}


def test_start_returns_none_when_port_taken(server):
    _, base = server
    port = int(base.rsplit(":", 1)[1])
    assert start_web_server(GameState(), host="127.0.0.1", port=port) is None


def test_web_config_defaults_and_env(monkeypatch):
    monkeypatch.delenv("BINGO_WEB_HOST", raising=False)
    monkeypatch.delenv("BINGO_WEB_PORT", raising=False)
    assert web_config() == ("0.0.0.0", 8000)
    monkeypatch.setenv("BINGO_WEB_HOST", "127.0.0.1")
    monkeypatch.setenv("BINGO_WEB_PORT", "9000")
    assert web_config() == ("127.0.0.1", 9000)
    monkeypatch.setenv("BINGO_WEB_PORT", "not-a-port")
    assert web_config()[1] == 8000
