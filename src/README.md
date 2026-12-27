# Source code

| Folder | What it is |
|---|---|
| `app/` | The control app (user space C program): `pigeon_app` |

## Build and run

    cd src
    make              # build it, for the Pi (ARM64)
    make install      # copy it to pi_rootfs/root/app/
    ../deploy.sh      # send it to the Pi

On the Pi:

    cd /root/app
    ./pigeon_app                # run the app

`make clean` removes everything `make` built. Built files are not in git.

## Cross-compiling

The Pi is ARM64 and the PC is x86, so the normal `gcc` cannot be used.
The Makefile uses Buildroot's compiler
(`../buildroot-2026.08/output/host/bin/aarch64-linux-gcc`), which builds
against the same libraries as the Pi image. Buildroot must have been built
once. Another Buildroot
folder: `make BR_OUTPUT=/path/to/buildroot/output`.

New `.c` files in `app/` are picked up by themselves.

## VS Code (clangd)

Run `make` once in `src/`: it also writes `app/compile_commands.json` (the
exact compile command of each file), which VS Code's clangd reads to check
the code with the Pi's headers.
`.vscode/settings.json` (not in git: `.vscode/` is ignored) points clangd at
the ARM64 compiler with `--query-driver=**/output/host/bin/aarch64-linux-*`.
New red squiggles after adding a file: run `make` again, then in VS Code
"clangd: Restart language server" (Ctrl+Shift+P).
