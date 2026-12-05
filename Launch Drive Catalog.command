#!/bin/zsh
cd -- "${0:A:h}" || exit 1
PYTHON=/Library/Frameworks/Python.framework/Versions/3.15/bin/python3
if [[ ! -x "$PYTHON" ]]; then
  PYTHON=$(command -v python3)
fi
exec "$PYTHON" drive_catalog.py
