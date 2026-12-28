# one.sh SEED CELLS FACE : a whole world from nothing
set -e; [ -n "$4" ] || node plates.js $1 out/p$1; node refine.js out/p$1 out/r$1 $2 | tail -1; python paint.py out/r$1 out/f$1 $3 >/dev/null; python view.py out/v$1.png out/f$1 20 0 90 20 120 90 -20 240 90
