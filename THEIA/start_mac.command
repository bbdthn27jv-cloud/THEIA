#!/bin/bash
cd "$(dirname "$0")"
if [ ! -d .venv ]; then python3 -m venv .venv; fi
source .venv/bin/activate
pip install -r requirements.txt
if [ -f .env ]; then set -a; source .env; set +a; fi
uvicorn app:app --reload
