"""Set up and open the dashboard with one command: python start.py

It makes a private .venv folder here, installs what is needed, starts the agents and opens the page.
It looks for a local AI model and uses scripted replies if there is none. Extra words, such as --offline or --keep, go to the dashboard.
"""
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import venv
import webbrowser
from pathlib import Path

HERE = Path(__file__).resolve().parent
PYTHON = HERE / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
READY = HERE / ".venv" / "ready.txt"  # what was installed, so a second start is quick
NEEDS = HERE / "requirements.txt"
PAGE = "http://127.0.0.1:8000"


def install():
    if not PYTHON.exists():
        print("Making a private folder for this project (.venv)...")
        venv.create(HERE / ".venv", with_pip=True)
    if not READY.exists() or READY.read_text() != NEEDS.read_text():
        print("Installing what is needed. This can take a minute...")
        subprocess.run([PYTHON, "-m", "pip", "install", "-q", "--disable-pip-version-check", "-r", NEEDS], check=True)
        READY.write_text(NEEDS.read_text())


def open_when_ready():
    for _ in range(120):
        try:
            urllib.request.urlopen(PAGE, timeout=2).close()
            return webbrowser.open(PAGE)
        except OSError:
            time.sleep(0.5)


def main():
    if sys.version_info < (3, 11):
        sys.exit(f"This needs Python 3.11 or newer. You have {sys.version.split()[0]}.")
    with socket.socket() as probe:
        if probe.connect_ex(("127.0.0.1", 8000)) == 0:
            sys.exit(f"Something is already running at {PAGE}. If it is this dashboard, open that page. If not, close it first.")
    try:
        install()
    except subprocess.CalledProcessError:
        sys.exit("The install did not finish. Check your internet connection and run this again.")
    threading.Thread(target=open_when_ready, daemon=True).start()
    print("Starting. Press Ctrl+C here to stop.")
    try:
        sys.exit(subprocess.run([PYTHON, "-m", "teachback.server", *sys.argv[1:]], cwd=HERE).returncode)
    except KeyboardInterrupt:
        print("Stopped.")


if __name__ == "__main__":
    main()
