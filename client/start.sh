#!/bin/bash
set -e

# Tworzy venv, jeśli jeszcze nie istnieje
if [ ! -d "venv" ]; then
    python3 -m venv venv
fi

# Instaluje bibliotekę i uruchamia skrypt z użyciem venv
./venv/bin/pip install requests cryptography
./venv/bin/python client.py