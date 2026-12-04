#!/bin/sh
# Copy the app (and your .env) onto a Tufty 2350 in disk mode.
# Usage: tools/install.sh [/Volumes/TUFTY]
set -e
VOL="${1:-/Volumes/TUFTY}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DEST="$VOL/apps/curriculum_explorer"

if [ ! -d "$VOL/apps" ]; then
  echo "Can't find $VOL/apps. Tap RESET twice to put the Tufty in disk mode, or pass the drive path." >&2
  exit 1
fi

mkdir -p "$DEST"
rsync -rt --delete --exclude '__pycache__' --exclude '._*' --exclude '.DS_Store' --exclude '.env' \
  "$ROOT/app/curriculum_explorer/" "$DEST/"

if [ -f "$ROOT/.env" ]; then
  cp "$ROOT/.env" "$DEST/.env"
  echo "Copied .env"
else
  echo "No .env in the repo - copy .env.example to .env and add OAK_API_KEY first." >&2
fi

# Remove macOS AppleDouble (._*) files from the FAT drive
command -v dot_clean >/dev/null && dot_clean -m "$DEST" || true
sync
echo "Installed to $DEST. Eject the drive, then open Curriculum Explorer from the menu."
