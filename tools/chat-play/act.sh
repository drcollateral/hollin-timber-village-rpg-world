#!/bin/bash
# act.sh JOBS_FOLDER PORT < the player's words.   Run from the game folder, with its .venv made.
P=.venv/bin/python; [ -x .venv/Scripts/python.exe ] && P=.venv/Scripts/python.exe
rm -f "$1/scene.done"; HOLLIN_PORT=$2 PYTHONUTF8=1 $P chat.py act > "$1/scene.log" 2>&1; touch "$1/scene.done"
