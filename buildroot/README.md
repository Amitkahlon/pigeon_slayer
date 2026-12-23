# Buildroot external tree

Everything Buildroot needs from this project, kept outside Buildroot itself
(a "BR2_EXTERNAL" tree). Buildroot stays the official, unmodified release.

| Path | What it is |
|---|---|
| `external.desc`, `external.mk`, `Config.in` | Tell Buildroot about this folder and its packages |
| `configs/pigeon_slayer_rpi5_defconfig` | The build recipe: toolchain, kernel, packages, overlays |
| `board/rpi5/config.txt` | Pi boot config: serial port, I2C, IMX415 camera (`rotation=0`) |
| `board/rpi5/cmdline.txt` | Kernel command line (serial console, Wi-Fi driver options) |
| `board/rpi5/linux-patches/` | Kernel patches (enables the serial port UART0) |
| `board/rpi5/overlay/` | Files copied into the image: Wi-Fi start-up, network, `S36i2cdev` |
| `board/rpi5/wpa_supplicant.conf.example` | Wi-Fi settings template (see below) |
| `package/libpisp/` | Raspberry Pi 5 image signal processor helper library |
| `package/libcamera-rpi/` | Raspberry Pi's libcamera fork (see below) |

The app code in `../pi_rootfs/` is the second overlay, so it is in the image too.

## Build

Use the official Buildroot 2026.08 (https://buildroot.org/downloads/buildroot-2026.08.tar.gz),
next to this project:

    cd buildroot-2026.08
    make BR2_EXTERNAL=../pigeon_slayer/buildroot pigeon_slayer_rpi5_defconfig   # once
    make                                                                         # the image
    # result: output/images/sdcard.img

Buildroot remembers the external folder, so later just run `make`.
To reuse downloads from another Buildroot folder: `BR2_DL_DIR=/path/to/dl make`.

After changing `board/rpi5/config.txt` or `cmdline.txt`, run
`make rpi-firmware-rebuild && make`, or the change does not reach the image.

## Wi-Fi

The real `board/rpi5/overlay/etc/wpa_supplicant.conf` holds the Wi-Fi password,
so git ignores it. On a fresh clone, copy the template and fill it in:

    cp board/rpi5/wpa_supplicant.conf.example board/rpi5/overlay/etc/wpa_supplicant.conf

## Why libcamera-rpi instead of Buildroot's libcamera

Upstream libcamera (Buildroot's `libcamera` package) is written for the mainline
Linux kernel. The image uses the Raspberry Pi kernel, whose camera receiver
(rp1-cfe) names and numbers its parts differently, so upstream libcamera lists
no camera. Raspberry Pi's fork matches their kernel. To update it, change
`LIBCAMERA_RPI_VERSION` to a newer tag from https://github.com/raspberrypi/libcamera/tags
and update the checksum in `libcamera-rpi.hash`.
After changing the version: `make libcamera-rpi-dirclean && make`.
