import os
import sys
import json
import time
import pickle
import tempfile
import subprocess
import platform
from pathlib import Path
import pygame
import numpy as np
import azure.cognitiveservices.speech as speechsdk
from typing import List, Optional, Tuple, Dict, Any, Union
from dotenv import load_dotenv
from gtts import gTTS


# ---------------------------------------------------------------------------
# Path helpers
#
# When running from source, assets live in <repo>/assets/. When frozen with
# PyInstaller (--onefile), read-only assets are extracted to sys._MEIPASS,
# while user data (secrets.env, bingo_data.pkl) must stay writable next to
# the executable, never inside the temporary extraction folder.
# ---------------------------------------------------------------------------

def _is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def _repo_root() -> Path:
    # bingo_xdraw/utils.py -> repo root is the package's parent directory
    return Path(__file__).resolve().parent.parent


def get_resource_path(*parts: str) -> Path:
    """Absolute path to a read-only bundled asset under assets/."""
    if _is_frozen() and hasattr(sys, "_MEIPASS"):
        base = Path(sys._MEIPASS)
    else:
        base = _repo_root()
    return base.joinpath(*parts)


def get_user_files_dir() -> Path:
    """Writable user_files/ directory next to the exe (frozen) or repo root."""
    if _is_frozen():
        base = Path(sys.executable).resolve().parent
    else:
        base = _repo_root()
    user_files = base / "user_files"
    user_files.mkdir(parents=True, exist_ok=True)
    return user_files


def get_secrets_path() -> Path:
    return get_user_files_dir() / "secrets.env"


def get_bingo_data_path() -> Path:
    return get_user_files_dir() / "bingo_data.pkl"


def get_voice_languages_path() -> Path:
    """Bundled voice_languages.json, falling back to a user_files/ copy."""
    bundled = get_resource_path("assets", "voice_languages.json")
    if bundled.is_file():
        return bundled
    return get_user_files_dir() / "voice_languages.json"


def save_numbers_to_file(filename: str, bingo_numbers: List[int], withdrawn_numbers: List[int]) -> None:
    """
    Save bingo numbers and withdrawn numbers to a binary file using pickle.

    Parameters:
    - filename (str): The name of the file to save the data.
    - bingo_numbers (List[int]): List of available bingo numbers.
    - withdrawn_numbers (List[int]): List of withdrawn bingo numbers.

    Returns:
    None
    """
    with open(filename, 'wb') as file:
        data = {
            'bingo_numbers': bingo_numbers,
            'withdrawn_numbers': withdrawn_numbers,
        }
        pickle.dump(data, file)


def load_numbers_from_file(filename: str, max_bingo_number: int) -> Tuple[List[int], List[int]]:
    """
    Load bingo numbers and withdrawn numbers from a binary file using pickle.

    Parameters:
    - filename (str): The name of the file to load the data.
    - max_bingo_number (int): The maximum bingo number allowed.

    Returns:
    Tuple[List[int], List[int]]: A tuple containing the loaded bingo numbers and withdrawn numbers.
    If the file is not found, default bingo numbers and an empty withdrawn numbers list are returned.
    """
    try:
        with open(filename, 'rb') as file:
            data = pickle.load(file)
            return data['bingo_numbers'], data['withdrawn_numbers']
    except FileNotFoundError:
        return list(range(1, max_bingo_number + 1)), []


def withdraw_number(bingo_numbers: List[int], withdrawn_numbers: List[int]) -> Optional[int]:
    """
    Withdraw a random number from the available bingo numbers.

    Parameters:
    - bingo_numbers (List[int]): List of available bingo numbers.
    - withdrawn_numbers (List[int]): List of withdrawn bingo numbers.

    Returns:
    Optional[int]: The withdrawn number or None if no numbers are available.
    """
    if bingo_numbers:
        index_to_remove = np.random.randint(len(bingo_numbers))
        removed_element = bingo_numbers.pop(index_to_remove)
        withdrawn_numbers.append(removed_element)
        return removed_element
    else:
        return None


def cancel_withdraw(bingo_numbers: List[int], withdrawn_numbers: List[int]) -> Optional[int]:
    """
    Cancel the last withdrawal and return the number to the available bingo numbers.

    Parameters:
    - bingo_numbers (List[int]): List of available bingo numbers.
    - withdrawn_numbers (List[int]): List of withdrawn bingo numbers.

    Returns:
    Optional[int]: The last withdrawn number or None if no withdrawals have been made.
    """
    if withdrawn_numbers:
        last_element_removed = withdrawn_numbers.pop(-1)
        bingo_numbers.append(last_element_removed)
        bingo_numbers.sort()
        return last_element_removed
    else:
        return None


def add_number(bingo_numbers: List[int], withdrawn_numbers: List[int], number: int) -> Tuple[bool, str]:
    """
    Add a number to the available bingo numbers and sort the list.

    Parameters:
    - bingo_numbers (List[int]): List of available bingo numbers.
    - withdrawn_numbers (List[int]): List of withdrawn bingo numbers.
    - number (int): The number to be added to the list.

    Returns:
    Tuple[bool, str]: A tuple containing a boolean indicating success and a message.
    """
    if number in bingo_numbers:
        return False, f"Number {number} is already in the available numbers list."
    if number in withdrawn_numbers:
        return False, f"Number {number} is already in the withdrawn numbers list."
    bingo_numbers.append(number)
    bingo_numbers.sort()
    return True, f"Number {number} successfully added."


def check_bingo(numbers_to_check: List[int], withdrawn_numbers: List[int]) -> Tuple[List[str], bool]:
    """
    Check the status of specified bingo numbers against the withdrawn numbers.

    Parameters:
    - numbers_to_check (List[int]): List of bingo numbers to check.
    - withdrawn_numbers (List[int]): List of withdrawn bingo numbers.

    Returns:
    Tuple[List[str], bool]: A tuple containing a list of statuses ("Withdrawn" or "Not Withdrawn")
    for each number and a boolean indicating whether all numbers have been withdrawn.
    """
    status = [num in withdrawn_numbers for num in numbers_to_check]
    result = ["Withdrawn" if s else "Not Withdrawn" for s in status]
    return result, all(status)


def _play_and_wait(tmp_path: str, timeout: float = 60.0) -> None:
    """Play a generated audio file with pygame, waiting until playback ends.

    pygame's music.play() is asynchronous, so deleting the temp file
    immediately (as before) could truncate the announcement. Poll get_busy()
    with a timeout instead; in mocked tests get_busy() reports not busy.
    """
    pygame.mixer.init()
    pygame.mixer.music.load(tmp_path)
    pygame.mixer.music.play()
    deadline = time.monotonic() + timeout
    try:
        while pygame.mixer.music.get_busy() and time.monotonic() < deadline:
            time.sleep(0.1)
    except Exception:
        # e.g. mixer not actually initialized (unit tests mock init/play):
        # treat as playback finished rather than aborting cleanup.
        pass


def speak_local_tts(text: str, language: str = "en") -> None:
    """
    Synthesize and play text using eSpeak (offline, no internet required).
    
    This is a truly local/offline solution that works without internet. eSpeak is available on:
    - Windows: Built-in or install via NSSM/Chocolatey
    - macOS: Install via Homebrew (brew install espeak-ng)
    - Linux/WSL: Install via apt (sudo apt-get install espeak-ng)

    Parameters:
    - text (str): The text to be spoken.
    - language (str): The language code (e.g., 'en', 'pt', 'es', 'fr'). Default is 'en'.

    Returns:
    None
    """
    try:
        # Determine the espeak command based on OS
        espeak_cmd = "espeak-ng" if platform.system() == "Linux" else "espeak"
        
        # Use temporary file for audio output
        with tempfile.NamedTemporaryFile(suffix='.wav', delete=False) as tmp_file:
            tmp_path = tmp_file.name
        
        # Run espeak to generate audio file
        command = [espeak_cmd, "-v", language, "-w", tmp_path, text]
        subprocess.run(command, capture_output=True, check=True)
        
        # Play the audio using pygame, waiting for playback to finish
        _play_and_wait(tmp_path)

        # Clean up temporary file
        os.remove(tmp_path)

    except FileNotFoundError:
        print("Error: espeak or espeak-ng not found.")
        if platform.system() == "Darwin":  # macOS
            print("Install with: brew install espeak-ng")
        elif platform.system() == "Linux":  # Linux/WSL
            print("Install with: sudo apt-get install espeak-ng")
        else:
            print("Please install eSpeak from: http://espeak.sourceforge.net/")
    except subprocess.CalledProcessError as e:
        print(f"Error running espeak: {e}")
    except Exception as e:
        print(f"Error with eSpeak TTS: {e}")


def speak_google_tts(text: str, language: str = "en") -> None:
    """
    Synthesize and play text using Google Text-to-Speech (gTTS).
    
    This requires internet connection but works reliably across all platforms.

    Parameters:
    - text (str): The text to be spoken.
    - language (str): The language code (e.g., 'en', 'pt', 'es', 'fr'). Default is 'en'.

    Returns:
    None
    """
    try:
        # Create gTTS object and save to temporary file
        tts = gTTS(text=text, lang=language, slow=False)
        
        # Use temporary file for audio
        with tempfile.NamedTemporaryFile(suffix='.mp3', delete=False) as tmp_file:
            tmp_path = tmp_file.name
        
        tts.save(tmp_path)
        
        # Play the audio using pygame (already available in project),
        # waiting for playback to finish
        _play_and_wait(tmp_path)

        # Clean up temporary file
        os.remove(tmp_path)
                
    except Exception as e:
        print(f"Error with gTTS: {e}")


def initialize_speech_service(
    dotenv_path: Optional[Union[str, os.PathLike]] = None,
    voice_languages_file: Optional[Union[str, os.PathLike]] = None,
) -> Tuple[Optional[Any], Optional[Any], Dict[str, Dict[str, str]]]:
    """
    Initializes the speech service with either Azure Speech Service or local gTTS.

    Parameters:
    - dotenv_path (str | Path | None): The path to the .env file containing the Azure Speech API keys.
        Defaults to user_files/secrets.env next to the executable (frozen) or script.
    - voice_languages_file (str | Path | None): The path to the JSON file containing voice language configurations.
        Defaults to the bundled voice_languages.json.

    Returns:
        tuple: A tuple containing (speech_config, audio_config, voice_languages) for Azure,
               or (None, None, voice_languages) for local TTS.
    """
    if dotenv_path is None:
        dotenv_path = get_secrets_path()
    if voice_languages_file is None:
        voice_languages_file = get_voice_languages_path()

    # Load environment variables from .env file (no-op if it does not exist)
    load_dotenv(dotenv_path)

    # Open and load the voice languages file
    with open(voice_languages_file, 'r', encoding='utf-8') as file:
        voice_languages = json.load(file)

    try:
        # Get Azure subscription key and region from environment variables
        SPEECH_KEY = os.getenv("SPEECH_KEY")
        SPEECH_REGION = os.getenv("SPEECH_REGION")

        if not SPEECH_KEY or not SPEECH_REGION:
            print("Warning: Azure Speech credentials not found. Falling back to Google TTS.")
            return None, None, voice_languages

        # Configure the Azure Speech Service using environment variables for security
        speech_config = speechsdk.SpeechConfig(subscription=SPEECH_KEY, region=SPEECH_REGION)

        # Set the audio output configuration to use the default speaker for playback
        audio_config = speechsdk.audio.AudioOutputConfig(use_default_speaker=True)

        return speech_config, audio_config, voice_languages
    except Exception as e:
        print(f"Warning: Could not initialize Azure Speech Service: {e}. Falling back to Google TTS.")
        return None, None, voice_languages