# Pigeon Slayer

Raspberry Pi 5 with an Arducam IMX415 camera on a Waveshare Pan-Tilt HAT.

| Folder | What it is |
|---|---|
| `pi_rootfs/` | Files for the Pi, laid out like its filesystem (`pi_rootfs/root/pantilt` = `/root/pantilt`) |
| `pi_rootfs/root/pantilt/` | Pan-tilt driver and control scripts (see its README) |
| `pi_rootfs/root/vision/` | Bird detection: camera, AI model, live view, messages to the C app (see its README) |
| `buildroot/` | Buildroot external tree: defconfig, board files, packages (see its README) |
| `docs/` | Proposal, PDR, diagrams |
| `deploy.sh` | Copies `pi_rootfs/` to the Pi over SSH |

## Getting code onto the Pi

Quick, while developing (asks for the Pi's password, `root`):

    ./deploy.sh              # copy everything
    ./deploy.sh --dry-run    # just list what would be copied

It only adds or overwrites files; it never deletes anything on the Pi.
`pantilt_config.json` is skipped, because the Pi saves your calibration there.

## Building the SD card image

With the official Buildroot 2026.08 next to this folder:

    cd ../buildroot-2026.08
    make BR2_EXTERNAL=../pigeon_slayer/buildroot pigeon_slayer_rpi5_defconfig   # once
    make

The image (`output/images/sdcard.img`) contains `pi_rootfs/` too.
Details, Wi-Fi setup and why libcamera is special: `buildroot/README.md`.
