#!/bin/zsh -f
cd -- "${0:A:h}" || exit 1
source tools/prepare_local.zsh || exit 1
prepare_stocklab cli || exit 1
exec .venv/bin/python -I -X utf8 tools/trial.py
