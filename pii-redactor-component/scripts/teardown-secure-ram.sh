#!/usr/bin/env bash
set -euo pipefail

MOUNT="${HOME}/SecureRAM"

is_mounted() {
  [[ -d "$MOUNT" ]] && [[ "$(stat -f %d "$MOUNT")" != "$(stat -f %d "$HOME")" ]]
}

if is_mounted; then
  DEV="$(df -P "$MOUNT" | awk 'NR==2 { print $1 }')"
  if ! hdiutil detach "$MOUNT" >/dev/null 2>&1; then
    umount "$MOUNT"
  fi
  if [[ -n "$DEV" ]]; then
    hdiutil detach "$DEV" >/dev/null 2>&1 || diskutil eject "$DEV" >/dev/null 2>&1 || true
  fi
fi

if is_mounted; then
  echo "error: ${MOUNT} is still mounted. Stop any process using it, then retry." >&2
  exit 1
fi

if [[ -d "$MOUNT" ]]; then
  rmdir "$MOUNT"
fi

echo "SecureRAM removed."
