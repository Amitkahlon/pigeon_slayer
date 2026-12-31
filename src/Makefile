# Build the Pigeon Slayer programs for the Pi, and put them in pi_rootfs/.
# Every folder with .c or .cpp files, at any depth, becomes one program named
# pigeon_<folder>: app/ -> app/pigeon_app, camera/ -> camera/pigeon_camera
# Only lib/ is different: it has the shared code that every program can use.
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
CXX           := $(CROSS_COMPILE)g++
AR            := $(CROSS_COMPILE)ar
INSTALL_DIR   := $(abspath $(CURDIR)/../pi_rootfs/root/app)

CFLAGS ?= -O2 -Wall -Wextra

# OpenCV is a C++ library: only the .cpp files use it
CXXFLAGS ?= $(CFLAGS) -I$(BR_OUTPUT)/staging/usr/include/opencv4
# --as-needed: a program that doesn't use OpenCV doesn't depend on it
CXXLIBS  := -Wl,--as-needed -lopencv_dnn -lopencv_imgproc -lopencv_core -lperiphery

# All source files, the folders they are in, and the program each folder makes
SOURCES  := $(patsubst ./%,%,$(shell find . -mindepth 2 \( -name '*.c' -o -name '*.cpp' \)))
HEADERS  := $(patsubst ./%,%,$(shell find . -mindepth 2 -name '*.h'))
OBJECTS  := $(addsuffix .o,$(basename $(SOURCES)))
DIRS     := $(patsubst %/,%,$(sort $(dir $(SOURCES))))
PROGRAMS := $(foreach d,$(filter-out lib,$(DIRS)),$(d)/pigeon_$(notdir $(d)))
COMMANDS := $(addsuffix /compile_commands.json,$(DIRS))

# The shared code, packed into one file. The linker takes from it only the
# .o files a program really uses
LIB := lib/libpigeon.a

# Code a folder uses from another folder: USES_<folder> := other/file.o
USES_servo := app/servo.o
USES_camera := app/servo.o
USES_search := app/servo.o

.PHONY: all install clean check-buildroot

all: $(PROGRAMS) $(COMMANDS)

check-buildroot:
	@test -x $(CC) || { echo "No cross-compiler at $(CC)"; \
	    echo "Build Buildroot first, or set BR_OUTPUT=..."; exit 1; }

# Step 1: every source file is compiled into an object file (.o)
%.o: %.c $(HEADERS) | check-buildroot
	$(CC) $(CFLAGS) -c -o $@ $<

%.o: %.cpp $(HEADERS) | check-buildroot
	$(CXX) $(CXXFLAGS) -c -o $@ $<

$(LIB): $(filter lib/%,$(OBJECTS))
	rm -f $@
	$(AR) rcs $@ $^

# Step 2: the .o files of one folder ($(1)) are linked into one program,
# together with the shared code and OpenCV
define program_rule
$(1)/pigeon_$(notdir $(1)): $(filter $(1)/%,$(foreach o,$(OBJECTS),$(if $(filter $(1)/,$(dir $(o))),$(o)))) $(USES_$(notdir $(1))) $(LIB)
	$(CXX) -o $$@ $$^ $(CXXLIBS)
endef
$(foreach d,$(filter-out lib,$(DIRS)),$(eval $(call program_rule,$(d))))

# compile_commands.json: the exact compile command of each file in a folder,
# for VS Code's clangd code checking (red squiggles, go to definition)
$(COMMANDS): %/compile_commands.json: $(SOURCES) Makefile
	@{ echo '['; sep=; for f in $(CURDIR)/$*/*.c $(CURDIR)/$*/*.cpp; do \
	    [ -e "$$f" ] || continue; \
	    case "$$f" in *.cpp) set -- $(CXX) $(CXXFLAGS);; *) set -- $(CC) $(CFLAGS);; esac; \
	    args=; for a in "$$@" -c; do args="$$args\"$$a\", "; done; \
	    printf '%s{"directory": "%s", "file": "%s", "arguments": [%s"%s"]}\n' \
	        "$$sep" "$(CURDIR)/$*" "$$f" "$$args" "$$f"; \
	    sep=,; done; echo ']'; } > $@

install: all
	mkdir -p $(INSTALL_DIR)
	cp $(PROGRAMS) $(INSTALL_DIR)/
	@echo "Installed in $(INSTALL_DIR). Now: ../deploy.sh"

clean:
	rm -f $(PROGRAMS) $(LIB) $(OBJECTS) $(COMMANDS)
