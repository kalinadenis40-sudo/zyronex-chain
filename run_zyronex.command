#!/bin/bash
cd "$(dirname "$0")"

# Ищем python3
if command -v python3 >/dev/null 2>&1; then
  PY=python3
elif command -v python >/dev/null 2>&1; then
  PY=python
else
  echo "Python не найден. Установи Python 3 с python.org"
  exit 1
fi

$PY zyronex_node.py
read -n 1 -s -r -p "Нажми любую клавишу, чтобы закрыть окно..."
