#!/usr/bin/env bash
# Double-click launcher for Linux (and macOS). The first run sets everything up.
cd "$(dirname "$0")" || exit 1

pause() { echo; read -r -p "Press Enter to close this window..." _; }

if ! command -v python3 >/dev/null 2>&1; then
  echo "Python is not installed. See Step 1 in the README."; pause; exit 1
fi
if ! command -v ffmpeg >/dev/null 2>&1; then
  echo "ffmpeg is not installed. Install it with:  sudo apt install ffmpeg"; pause; exit 1
fi

if [ ! -x .venv/bin/python ]; then
  echo "First run: setting things up. This takes a few minutes, only once."
  python3 -m venv .venv || { echo "Could not create the Python environment. Try:  sudo apt install python3-venv"; pause; exit 1; }
  .venv/bin/pip install --quiet --upgrade pip
  .venv/bin/pip install --quiet -r requirements.txt || { echo "Installing helpers failed. Check your internet connection."; rm -rf .venv; pause; exit 1; }
fi

.venv/bin/python doodlify.py "$@"
pause
