#!/bin/bash
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# Tworzy venv, jeśli jeszcze nie istnieje
if [ ! -d "venv" ]; then
    python3 -m venv venv
fi

# Instaluje zależności i uruchamia serwer z użyciem venv
./venv/bin/pip install -r requirements.txt
./venv/bin/python -u main.py