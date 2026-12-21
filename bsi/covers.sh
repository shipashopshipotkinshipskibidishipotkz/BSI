#!/usr/bin/env bash
# covers.cmd passes a Windows path as one argument, including for non-ASCII album names.
set -euo pipefail
folder=$(wslpath -a "$1")
if [[ ! -d "$folder" || "$folder" == / || "$folder" =~ ^/mnt/[a-z]/?$ ]]; then
    echo "Select a local music folder accessible from WSL, not a drive root." >&2
    exit 1
fi
exec python3 tools/make_covers.py "$folder"
