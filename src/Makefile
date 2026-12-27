# Build the Pigeon Slayer app for the Pi, and put it in pi_rootfs/.
#
#   make            build the app (for the Pi, ARM64)
#   make install    copy it to pi_rootfs/root/app/ (then ./deploy.sh)
#   make clean      remove what make built
#
# The Pi is ARM64, the PC is x86: everything is built with the compiler
# Buildroot made (cross-compiling). Buildroot's output folder, by default
# the official Buildroot next to this repo; change it with
#   make BR_OUTPUT=/path/to/buildroot/output
BR_OUTPUT ?= $(abspath $(CURDIR)/../../buildroot-2026.08/output)

CROSS_COMPILE := $(BR_OUTPUT)/host/bin/aarch64-linux-
CC            := $(CROSS_COMPILE)gcc
INSTALL_DIR   := $(abspath $(CURDIR)/../pi_rootfs/root/app)

CFLAGS ?= -O2 -Wall -Wextra

APP := app/pigeon_app

.PHONY: all app install clean check-buildroot

# compile_commands.json: the exact compile command of each file, for
# VS Code's clangd code checking (red squiggles, go to definition)
all: app app/compile_commands.json

check-buildroot:
	@test -x $(CC) || { echo "No cross-compiler at $(CC)"; \
	    echo "Build Buildroot first, or set BR_OUTPUT=..."; exit 1; }

app: check-buildroot $(APP)

# The app: every .c file in app/ is compiled into one program
$(APP): $(wildcard app/*.c) $(wildcard app/*.h)
	$(CC) $(CFLAGS) -o $@ $(filter %.c,$^)

app/compile_commands.json: $(wildcard app/*.c) Makefile
	@{ echo '['; sep=; for f in $(abspath $(wildcard app/*.c)); do \
	    printf '%s{"directory": "%s", "file": "%s", "arguments": ["%s", %s"-c", "%s"]}\n' \
	        "$$sep" "$(CURDIR)/app" "$$f" "$(CC)" '$(foreach w,$(CFLAGS),"$(w)", )' "$$f"; \
	    sep=,; done; echo ']'; } > $@

install: all
	mkdir -p $(INSTALL_DIR)
	cp $(APP) $(INSTALL_DIR)/
	@echo "Installed in $(INSTALL_DIR). Now: ../deploy.sh"

clean:
	rm -f $(APP) app/compile_commands.json
