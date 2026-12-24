# Pigeon Slayer

Raspberry Pi 5 with an Arducam IMX415 camera on a Waveshare Pan-Tilt HAT.

| Folder | What it is |
|---|---|
| `src/` | C source: the control app and the `pigeon_ctrl` kernel module (see its README) |
| `buildroot/` | Buildroot external tree: defconfig, board files, packages (see its README) |
| `pi_rootfs/` | Files for the Pi, laid out like its filesystem (`pi_rootfs/root/x` = `/root/x`); copied into the image |
| `docs/` | Proposal, PDR, diagrams |
| `deploy.sh` | Copies `pi_rootfs/` to the Pi over SSH |
| `undeploy.sh` | Deletes from the Pi the files `pi_rootfs/` has |

The Python proof of concept (pan-tilt control, bird detection, aiming) is
on the `poc` branch.

## Getting code onto the Pi

Quick, while developing (asks for the Pi's password, `root`):

    ./deploy.sh              # copy everything in pi_rootfs/
    ./deploy.sh --dry-run    # just list what would be copied

It only adds or overwrites files; it never deletes anything on the Pi.

To remove them again (asks first):

    ./undeploy.sh            # delete on the Pi every file that is in pi_rootfs/
    ./undeploy.sh --dry-run  # just list what would be deleted

Folders left empty are removed too (never top-level ones like `/root`);
other files on the Pi are not touched.

## Building the SD card image

With the official Buildroot 2026.08 next to this folder:

    cd ../buildroot-2026.08
    make BR2_EXTERNAL=../pigeon_slayer/buildroot pigeon_slayer_rpi5_defconfig   # once
    make

The image (`output/images/sdcard.img`) contains `pi_rootfs/` too.
Details, Wi-Fi setup and why libcamera is special: `buildroot/README.md`.
