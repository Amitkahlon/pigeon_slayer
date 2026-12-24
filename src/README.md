# Source code

| Folder | What it is |
|---|---|
| `app/` | The control app (user space C program): `pigeon_app` |
| `driver/` | The `pigeon_ctrl` kernel module |

## Build and run

    cd src
    make              # build both, for the Pi (ARM64)
    make install      # copy them to pi_rootfs/root/app/
    ../deploy.sh      # send them to the Pi

On the Pi:

    cd /root/app
    ./pigeon_app                # run the app
    insmod pigeon_ctrl.ko       # load the module (dmesg shows its messages)
    rmmod pigeon_ctrl           # unload it

`make clean` removes everything `make` built. Built files are not in git.

## Cross-compiling

The Pi is ARM64 and the PC is x86, so the normal `gcc` cannot be used.
The Makefile uses Buildroot's compiler
(`../buildroot-2026.08/output/host/bin/aarch64-linux-gcc`) and builds the
module against Buildroot's kernel (`output/build/linux-custom`), the same
kernel the Pi runs. Buildroot must have been built once. Another Buildroot
folder: `make BR_OUTPUT=/path/to/buildroot/output`.

New `.c` files in `app/` are picked up by themselves. For the module, list
them in `driver/Makefile` (see the comment there).

If `insmod` says `invalid module format`, the Pi runs a different kernel than
Buildroot built: flash the current image.

## VS Code (clangd)

Run `make` once in `src/`: it also writes `compile_commands.json` in `app/`
and `driver/` (the exact compile command of each file), which VS Code's
clangd reads to check the code with the Pi's headers and the kernel's.
`.vscode/settings.json` (not in git: `.vscode/` is ignored) points clangd at
the ARM64 compiler with `--query-driver=**/output/host/bin/aarch64-linux-*`, and
`driver/.clangd` drops a few gcc-only kernel flags clangd does not know.
New red squiggles after adding a file: run `make` again, then in VS Code
"clangd: Restart language server" (Ctrl+Shift+P).
