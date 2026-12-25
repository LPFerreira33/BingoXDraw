"""Tests for the path helpers used by the frozen (PyInstaller) and source builds."""

import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from bingo_xdraw.utils import (
    get_bingo_data_path,
    get_resource_path,
    get_secrets_path,
    get_user_files_dir,
    get_voice_languages_path,
    initialize_speech_service,
)


def _unfreeze(monkeypatch):
    monkeypatch.delattr(sys, "frozen", raising=False)
    monkeypatch.delattr(sys, "_MEIPASS", raising=False)


def test_resource_path_not_frozen_is_under_assets(monkeypatch):
    _unfreeze(monkeypatch)
    path = get_resource_path("assets", "sounds", "withdraw.mp3")
    assert path == Path(__file__).resolve().parent.parent / "assets" / "sounds" / "withdraw.mp3"
    assert path.is_file()


def test_resource_path_frozen_uses_meipass(monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path), raising=False)
    assert get_resource_path("assets", "sounds", "withdraw.mp3") == tmp_path / "assets" / "sounds" / "withdraw.mp3"


def test_user_files_dir_not_frozen_is_next_to_script(monkeypatch):
    _unfreeze(monkeypatch)
    user_files = get_user_files_dir()
    assert user_files == Path(__file__).resolve().parent.parent / "user_files"
    assert user_files.is_dir()


def test_user_files_dir_frozen_is_next_to_executable(monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(tmp_path / "BingoXDraw.exe"), raising=False)
    user_files = get_user_files_dir()
    assert user_files == tmp_path / "user_files"
    assert user_files.is_dir()  # created on demand


def test_writable_paths_live_in_user_files_dir(monkeypatch):
    _unfreeze(monkeypatch)
    assert get_secrets_path() == get_user_files_dir() / "secrets.env"
    assert get_bingo_data_path() == get_user_files_dir() / "bingo_data.pkl"


def test_voice_languages_path_points_at_bundled_file(monkeypatch):
    _unfreeze(monkeypatch)
    assert get_voice_languages_path().is_file()


def test_initialize_speech_service_defaults_load_voice_languages(monkeypatch, tmp_path):
    """With no explicit paths, defaults resolve and Azure falls back when no credentials."""
    _unfreeze(monkeypatch)
    monkeypatch.setenv("SPEECH_KEY", "")
    monkeypatch.setenv("SPEECH_REGION", "")
    # Point secrets at an empty file so load_dotenv cannot pick up a real key.
    empty_env = tmp_path / "secrets.env"
    empty_env.write_text("", encoding="utf-8")
    speech_config, audio_config, voice_languages = initialize_speech_service(
        dotenv_path=empty_env
    )
    assert speech_config is None
    assert audio_config is None
    assert "Português (Portugal)" in voice_languages
