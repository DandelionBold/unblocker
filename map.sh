#!/bin/sh
# Run: ./map.sh your-export.csv
exec python3 "$(dirname "$0")/map.py" "$@"
