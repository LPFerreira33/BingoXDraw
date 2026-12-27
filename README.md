# BingoXDraw

**BingoXDraw** is a Python-based bingo number management application that allows users to simulate a bingo game with various interactive features. Built using the PySimpleGUI library for an intuitive graphical user interface (GUI) and the pygame library for sound effects, this application offers the following capabilities:

- **Set Maximum Bingo Number**: Define the upper limit for the bingo number range.
- **Withdraw Bingo Numbers**: Randomly withdraw bingo numbers and play corresponding sound effects, with voice announcements using Azure Speech Service, Google Text-to-Speech, or local eSpeak.
- **Flexible Text-to-Speech**: Choose between **Azure Speech Service** (premium voices, requires credentials), **Google Text-to-Speech** (free, online), or **Local eSpeak** (free, offline) for voice announcements.
- **Cancel Last Withdrawal**: Undo the most recent withdrawal with a confirmation prompt and a sound alert.
- **Add New Numbers**: Dynamically add new numbers to the bingo pool.
- **Check Bingo**: Verify if a specific set of numbers forms a bingo by checking against withdrawn numbers, with success or failure sound notifications.
- **Persistent Data Storage**: The state of the bingo numbers and withdrawals is saved to a file, ensuring no data is lost between sessions even in case of unexpected app closures.

Featuring **Christmas-inspired sound effects**, the game adds a festive touch to the bingo experience. From jingles to celebratory win sounds, the sound design enhances the holiday atmosphere, making the game more fun and immersive.

The app is designed for both casual and serious bingo players, offering a variety of interactive features with a fun and engaging user experience. The voice language for announcements is customizable, with support for 12+ languages and voices, making the game more accessible and enjoyable for players around the world.


## 🔊 Text-to-Speech Options

BingoXDraw now supports three TTS providers:

### Azure Speech Service (Premium)
- High-quality, natural-sounding voices
- Supports advanced speech customization
- Requires Azure Speech API credentials
- Requires internet connection

### Google Text-to-Speech (Free, Online)
- No setup required
- Works out-of-the-box
- Requires internet connection
- Good quality synthesis

### Local (eSpeak) - Offline
- Works completely offline - no internet needed
- No API credentials required
- Available on all platforms (Windows, macOS, Linux, WSL)
- Slightly lower audio quality than cloud services
- Requires eSpeak installation on some systems (pre-installed on Windows, optional on macOS/Linux/WSL)

All three providers support the same 12+ languages and can be switched seamlessly.


## 📥 How to Run (End Users)

Download the latest release from the [Releases](../../releases) page:

- **Windows**: `BingoXDraw-windows.zip` — unzip and double-click `BingoXDraw.exe`.
- **Linux**: `BingoXDraw-linux.tar.gz` — extract and double-click `BingoXDraw` (or run `./BingoXDraw` from a terminal).

No Python installation is required: each release is a single-file executable built with PyInstaller (it is slower to start than an installed app, as it extracts its bundled assets on launch).

On first launch, a `user_files/` folder is created next to the executable. It stores `bingo_data.pkl` (your game state) and your `secrets.env` if you use Azure Speech. To use Azure Speech, copy the included `secrets.env.example` to `user_files/secrets.env` and fill in:

```env
SPEECH_KEY=your_azure_speech_key
SPEECH_REGION=your_azure_speech_region
```

If Azure credentials are not provided, the app will automatically use Google Text-to-Speech.

### Optional: Local (eSpeak) Setup (for offline TTS)
For completely offline text-to-speech without internet:

**Windows**: eSpeak is typically pre-installed. If not, download from http://espeak.sourceforge.net/

**Linux/WSL**: Install via apt:
```bash
sudo apt-get install espeak-ng
```

Once installed, you can select "Local (eSpeak)" in the GUI for offline operation.

### Optional: PulseAudio Setup (for WSL audio output)
If you're using WSL and want audio output from text-to-speech announcements:

```bash
sudo apt-get update
sudo apt-get install pulseaudio
pulseaudio --start
```

Note: Audio output is optional - text-to-speech synthesis works fine without it. PulseAudio is only needed if you want to hear the audio announcements in WSL.


## 🌐 Web Status Page

While the app is running, a read-only status page is served for other devices on the same Wi-Fi/LAN:

- **This PC**: http://127.0.0.1:8000/
- **Other devices**: http://\<this PC's LAN IP\>:8000/ — the app prints the URL on startup. On Windows, allow the port through the firewall once (the prompt appears on first launch).

The page shows the **last withdrawn number huge on screen** and, behind a collapsible "Full state" section, the full withdrawn/available lists. It only ever *reads* the game state — nobody on the network can draw or cancel numbers. A language button on the page switches only the page's own text between Portuguese and English; the desktop announcer is unaffected. Change the bind address/port with `BINGO_WEB_HOST` / `BINGO_WEB_PORT` (defaults: `0.0.0.0:8000`). The JSON API is available at `/api/state` and `/api/last-withdrawn`.

## 🛠️ Developer Setup

Prerequisite: **Python 3.12** (with pip and venv). Python is not auto-installed.

```shell
python3 -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m bingo_xdraw
```

The `notebooks/bingo_ui_nb.ipynb` notebook contains an older copy of the UI for exploration; `python -m bingo_xdraw` is the current entry point.

## 📁 Project Structure

```text
bingo_xdraw/    Python package: utils.py (logic, persistence, TTS), __main__.py (GUI)
assets/         Bundled assets: sounds/, voice_languages.json, bingo_icon.ico, images/
tests/          pytest suite (core logic, TTS, path helpers)
scripts/        Manual single-file builds: build_windows.bat, build_linux.sh
user_files/     Writable runtime state (gitignored): secrets.env, bingo_data.pkl
notebooks/      Legacy Jupyter copy of the UI
.github/        CI: tests + Windows/Linux single-file builds, release packaging
BingoXDraw.spec PyInstaller single-file build spec (used by scripts and CI)
```


## 🔨 Building the Single-File Binaries

Binaries are built by GitHub Actions (`.github/workflows/build.yml`, Python 3.12 matrix on Windows and Linux) and attached to GitHub Releases on `v*` tags. To build locally, run one of:

```shell
scripts\build_windows.bat   # Windows -> dist\BingoXDraw.exe
./scripts/build_linux.sh    # Linux   -> dist/BingoXDraw
```

Both scripts create a separate `.build-venv`, install `requirements.txt` + PyInstaller, and run `pyinstaller --noconfirm --clean BingoXDraw.spec`. The scripted build and the CI build use the same spec and produce the same single-file executable.


## 🧪 Testing

The project includes unit tests for the core logic and the TTS functions using pytest.

```shell
pytest tests/
```

To run tests with coverage analysis:

```shell
coverage run -m pytest tests/
coverage report -m
```


### 🖼️ UI Example of Withdrawing a Number

<img src="./assets/images/BingoXDraw_ui.png" alt="BingoXDraw_ui" style="max-width: 50%;"/>


## ⚖️ LICENSE
MIT License
