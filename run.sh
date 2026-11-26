#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"

if [ ! -d ".venv" ]; then
  python3 -m venv .venv
fi

source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
[ -f .env ] || cp .env.example .env

PYTHONPATH=src pytest -q
nohup .venv/bin/python -m streamlit run src/user_app.py --server.port 8501 --server.address 0.0.0.0 >/tmp/user_portal.log 2>&1 &
nohup .venv/bin/python -m streamlit run src/dev_app.py --server.port 8502 --server.address 0.0.0.0 >/tmp/dev_portal.log 2>&1 &

echo "OpsGate L1 Virtual Agent Production Stack Running:"
echo "  - User Portal:      http://localhost:8501"
echo "  - Developer Portal: http://localhost:8502"
