#!/usr/bin/env bash
# Copy the code in pi_rootfs/ to the Raspberry Pi over SSH.
#
# pi_rootfs/ is laid out like the Pi's filesystem, so each file goes to the
# same place there: pi_rootfs/root/pantilt/x.py -> /root/pantilt/x.py
#
#   ./deploy.sh              copy everything (asks for the Pi's password once)
#   ./deploy.sh --dry-run    only list what would be copied
#   PI=root@10.10.0.42 ./deploy.sh    use another Pi address
#
# Only files are copied (folders on the Pi keep their own permissions), and
# files are never deleted on the Pi. Files the Pi changes itself (listed in
# KEEP_ON_PI) are skipped, so a deploy doesn't overwrite them.
set -euo pipefail

PI="${PI:-root@10.52.67.79}"

# Files the Pi writes itself: the calibration saved by manual_pantilt_control.py
KEEP_ON_PI=(
    "./root/pantilt/pantilt_config.json"
)

cd "$(dirname "$0")/pi_rootfs"

# List the files to send: regular files and symlinks, minus Python caches,
# .gitkeep placeholders (they only keep empty folders in git)
# and the KEEP_ON_PI files. Null-separated, so spaces in names are safe.
list_files() {
    find . \( -name __pycache__ -prune \) -o \( -type f -o -type l \) \
        ! -name '*.pyc' ! -name .gitkeep -print0 | sort -z |
    while IFS= read -r -d '' f; do
        for keep in "${KEEP_ON_PI[@]}"; do
            [[ "$f" == "$keep" ]] && continue 2
        done
        printf '%s\0' "$f"
    done
}

if [[ "${1:-}" == "--dry-run" ]]; then
    echo "Would copy to $PI:"
    list_files | tr '\0' '\n' | sed 's|^\.|  |'
    exit 0
fi

echo "Copying to $PI ..."
# Pack the files into one tar stream (owned by root on the Pi) and unpack it
# at / on the Pi: one SSH connection, so one password prompt.
list_files |
    tar -cf - --owner=0 --group=0 --no-recursion --null -T - |
    ssh -o ConnectTimeout=8 "$PI" 'tar -xf - -C /'

list_files | tr '\0' '\n' | sed 's|^\.|  copied |'
echo "Done. Skipped (kept as they are on the Pi): ${KEEP_ON_PI[*]#.}"
