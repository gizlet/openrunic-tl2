#!/usr/bin/env bash
set -euo pipefail

project=$(CDPATH='' cd -- "$(dirname -- "$0")/.." && pwd)
cd "$project"

rm -rf "$project/dist"
python3 scripts/pack.py --out-dir "$project/dist"

gzls=("$project"/dist/io.gizlet.openrunic-tl2-*.gzl)
if [ "${#gzls[@]}" -ne 1 ] || [ ! -f "${gzls[0]}" ]; then
    echo "ERROR: expected exactly one .gzl in $project/dist" >&2
    exit 1
fi

python3 scripts/test_packaging.py --gzl "${gzls[0]}"
ls -lh "${gzls[0]}"
