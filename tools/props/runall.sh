#!/bin/bash
# sequential, resumable build in short-lived processes; every chunk takes one of the machine-wide heavy slots and gives it back
cd "$(dirname "$0")/../.."; PY=work/venv/bin/python
MAXN=8 tools/heavy.sh $PY tools/props/build.py .
while [ -f work/props/.more ]; do MAXN=8 tools/heavy.sh $PY tools/props/build.py .; done
