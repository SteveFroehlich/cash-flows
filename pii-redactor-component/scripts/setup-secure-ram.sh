#!/usr/bin/env bash
set -euo pipefail

MOUNT="${HOME}/SecureRAM"
INPUT_DIR="${MOUNT}/transactions"
RAM_SECTORS=1048576

is_mounted() {
  [[ -d "$MOUNT" ]] && [[ "$(stat -f %d "$MOUNT")" != "$(stat -f %d "$HOME")" ]]
}

disable_spotlight() {
  if mdutil -i off "$MOUNT" >/dev/null 2>&1; then
    return 0
  fi
  echo "Spotlight indexing needs root to disable on ${MOUNT}."
  if sudo mdutil -i off "$MOUNT"; then
    return 0
  fi
  echo "error: ${MOUNT} is mounted, but Spotlight indexing is still enabled." >&2
  echo "Run: sudo mdutil -i off ${MOUNT}" >&2
  return 1
}

prepare_input_dir() {
  chmod 700 "$MOUNT"
  mkdir -p "$INPUT_DIR"
  chmod 700 "$INPUT_DIR"
}

if is_mounted; then
  prepare_input_dir
  disable_spotlight
  echo "SecureRAM already mounted. Put raw files in ${INPUT_DIR}"
  exit 0
fi

if [[ -e "$MOUNT" && ! -d "$MOUNT" ]]; then
  echo "error: ${MOUNT} exists and is not a directory" >&2
  exit 1
fi

if [[ -d "$MOUNT" ]] && [[ -n "$(ls -A "$MOUNT")" ]]; then
  echo "error: ${MOUNT} exists, is not a RAM disk, and is not empty" >&2
  exit 1
fi

mkdir -m 700 -p "$MOUNT"
chmod 700 "$MOUNT"

RAM_DEV="$(hdiutil attach -nomount "ram://${RAM_SECTORS}" | awk 'NF { print $1; exit }')"
if [[ -z "$RAM_DEV" ]]; then
  echo "error: failed to attach RAM disk" >&2
  exit 1
fi

cleanup_attach() {
  umount "$MOUNT" >/dev/null 2>&1 || true
  hdiutil detach "$RAM_DEV" >/dev/null 2>&1 || diskutil eject "$RAM_DEV" >/dev/null 2>&1 || true
}
trap cleanup_attach EXIT

newfs_hfs -v SecureRAM "$RAM_DEV"
mount -t hfs -o owners,nosuid,nodev "$RAM_DEV" "$MOUNT"
prepare_input_dir
trap - EXIT

disable_spotlight
echo "SecureRAM ready. Put raw files in ${INPUT_DIR}"
