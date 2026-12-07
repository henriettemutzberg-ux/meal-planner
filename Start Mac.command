#!/bin/bash
cd "$(dirname "$0")" || exit 1
if [ ! -x .venv/bin/python ]; then
  python3 -m venv .venv || { echo "Bitte installiere zuerst Python 3."; read -r; exit 1; }
fi
if ! .venv/bin/python -c 'import streamlit, pandas' 2>/dev/null; then
  .venv/bin/python -m pip install -r requirements.txt || { echo "Installation fehlgeschlagen."; read -r; exit 1; }
fi
.venv/bin/python -m streamlit run app.py --server.address localhost --browser.gatherUsageStats false
