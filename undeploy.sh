#!/usr/bin/env bash
# Delete from the Pi the files that deploy.sh copied there: every file in
# pi_rootfs/ is removed at the same place on the Pi
# (pi_rootfs/root/app/x -> /root/app/x). Folders left empty are removed too,
# but never top-level ones like /root or /etc.
#
#   ./undeploy.sh             asks first, then deletes
#   ./undeploy.sh --dry-run   only lists what would be deleted
#   PI=root@other-ip ./undeploy.sh
#
# Only what is in pi_rootfs/ NOW: a file you already removed on the PC is
# not removed on the Pi. Nothing else on the Pi is touched.
set -euo pipefail

PI="${PI:-root@10.52.67.79}"

# Same as in deploy.sh: files the Pi writes itself are left alone
KEEP_ON_PI=(
    "./root/pantilt/pantilt_config.json"
)

cd "$(dirname "$0")/pi_rootfs"

list_files() {
    find . \( -name __pycache__ -prune \) -o \( -type f -o -type l \) \
        ! -name '*.pyc' ! -name .gitkeep -print | sort |
    while IFS= read -r f; do
        for keep in "${KEEP_ON_PI[@]}"; do
            [[ "$f" == "$keep" ]] && continue 2
        done
        echo "${f#.}"
    done
}

# Folders below the top level (/root/app, not /root), deepest first
list_dirs() {
    find . -mindepth 2 -type d ! -name __pycache__ | sort -r | sed 's|^\.||'
}

files=$(list_files)
if [[ -z "$files" ]]; then
    echo "pi_rootfs/ has no files: nothing to delete."
    exit 0
fi

echo "Would delete on $PI:"
echo "$files" | sed 's|^|  |'
[[ "${1:-}" == "--dry-run" ]] && exit 0

read -r -p "Delete these $(echo "$files" | wc -l) files on the Pi? [y/N] " answer
[[ "$answer" == [yY]* ]] || { echo "Nothing deleted."; exit 1; }

# Files: rm -f (a missing one is fine). Folders: rmdir only removes empty
# ones, so a folder with other files of yours in it stays.
{
    echo "$files" | sed 's|^|F |'
    list_dirs | sed 's|^|D |'
} | ssh -o ConnectTimeout=8 "$PI" '
    while IFS= read -r line; do
        path=${line#? }
        case "$line" in
            F*) rm -f "$path" && echo "  deleted $path" ;;
            D*) rmdir "$path" 2>/dev/null && echo "  removed empty folder $path" ;;
        esac
    done; true'
echo "Done."
