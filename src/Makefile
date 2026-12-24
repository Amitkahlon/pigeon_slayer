# Build the Pigeon Slayer programs for the Pi, and put them in pi_rootfs/.
#
#   make            build the app and the kernel module (for the Pi, ARM64)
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
KERNEL_DIR    := $(BR_OUTPUT)/build/linux-custom
INSTALL_DIR   := $(abspath $(CURDIR)/../pi_rootfs/root/app)

CFLAGS ?= -O2 -Wall -Wextra

APP := app/pigeon_app
MODULE := driver/pigeon_ctrl.ko

.PHONY: all app driver install clean check-buildroot

all: app driver

check-buildroot:
	@test -x $(CC) || { echo "No cross-compiler at $(CC)"; \
	    echo "Build Buildroot first, or set BR_OUTPUT=..."; exit 1; }

app: check-buildroot $(APP)

# The app: every .c file in app/ is compiled into one program
$(APP): $(wildcard app/*.c) $(wildcard app/*.h)
	$(CC) $(CFLAGS) -o $@ $(filter %.c,$^)

# The kernel module is built by the kernel's own build system (Kbuild),
# against the same kernel the Pi runs: see driver/Makefile
driver: check-buildroot
	$(MAKE) -C $(KERNEL_DIR) M=$(CURDIR)/driver \
	    ARCH=arm64 CROSS_COMPILE=$(CROSS_COMPILE) modules

install: all
	mkdir -p $(INSTALL_DIR)
	cp $(APP) $(MODULE) $(INSTALL_DIR)/
	@echo "Installed in $(INSTALL_DIR). Now: ../deploy.sh"

clean:
	rm -f $(APP)
	-$(MAKE) -C $(KERNEL_DIR) M=$(CURDIR)/driver \
	    ARCH=arm64 CROSS_COMPILE=$(CROSS_COMPILE) clean
