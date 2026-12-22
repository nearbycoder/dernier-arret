#!/bin/bash
# generator/packer launcher through the machine-wide heavy-job gate: bg.sh <module> [regex]
cd "$(dirname "$0")"; exec ../heavy.sh ../../work/venv/bin/python "$1.py" "$2"
