# Build the Pigeon Slayer programs for the Pi, and put them in pi_rootfs/.
# Every folder with .c files, at any depth, becomes one program named
# pigeon_<folder>: app/*.c -> app/pigeon_app, camera/*.c -> camera/pigeon_camera
#
#   make            build them (for the Pi, ARM64)
#   make install    copy them to pi_rootfs/root/app/ (then ./deploy.sh)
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

# All folders that have .c files, and the program each one makes
DIRS     := $(sort $(patsubst ./%/,%,$(dir $(shell find . -mindepth 2 -name '*.c'))))
PROGRAMS := $(foreach d,$(DIRS),$(d)/pigeon_$(notdir $(d)))

.PHONY: all install clean check-buildroot

# compile_commands.json: the exact compile command of each file, for
# VS Code's clangd code checking (red squiggles, go to definition)
all: $(PROGRAMS) app/compile_commands.json

check-buildroot:
	@test -x $(CC) || { echo "No cross-compiler at $(CC)"; \
	    echo "Build Buildroot first, or set BR_OUTPUT=..."; exit 1; }

# The rule for one folder ($(1)): all its .c files are compiled into one program
define program_rule
$(1)/pigeon_$(notdir $(1)): $(wildcard $(1)/*.c $(1)/*.h) | check-buildroot
	$$(CC) $$(CFLAGS) -o $$@ $$(filter %.c,$$^)
endef
$(foreach d,$(DIRS),$(eval $(call program_rule,$(d))))

app/compile_commands.json: $(wildcard app/*.c) Makefile
	@{ echo '['; sep=; for f in $(abspath $(wildcard app/*.c)); do \
	    printf '%s{"directory": "%s", "file": "%s", "arguments": ["%s", %s"-c", "%s"]}\n' \
	        "$$sep" "$(CURDIR)/app" "$$f" "$(CC)" '$(foreach w,$(CFLAGS),"$(w)", )' "$$f"; \
	    sep=,; done; echo ']'; } > $@

install: all
	mkdir -p $(INSTALL_DIR)
	cp $(PROGRAMS) $(INSTALL_DIR)/
	@echo "Installed in $(INSTALL_DIR). Now: ../deploy.sh"

clean:
	rm -f $(PROGRAMS) app/compile_commands.json
