################################################################################
#
# libcamera-rpi
#
################################################################################

# Raspberry Pi's fork of libcamera. Upstream libcamera (Buildroot's libcamera
# package) expects the mainline kernel's CFE entity names and pad layout, and
# lists no camera on the Raspberry Pi kernel (rpi-6.12.y) this image uses.
LIBCAMERA_RPI_SITE = https://github.com/raspberrypi/libcamera.git
LIBCAMERA_RPI_VERSION = v0.7.2+rpt20261009
LIBCAMERA_RPI_SITE_METHOD = git
LIBCAMERA_RPI_DEPENDENCIES = \
	host-openssl \
	host-pkgconf \
	host-python-jinja2 \
	host-python-ply \
	host-python-pyyaml \
	libyaml \
	gnutls \
	libpisp
LIBCAMERA_RPI_CONF_OPTS = \
	-Dauto_features=disabled \
	-Dandroid=disabled \
	-Ddocumentation=disabled \
	-Dtest=false \
	-Dwerror=false \
	-Dpipelines=rpi/pisp
LIBCAMERA_RPI_INSTALL_STAGING = YES
LIBCAMERA_RPI_LICENSE = \
	BSD-2-Clause (raspberrypi), \
	CC-BY-SA-4.0 (doc), \
	CC0-1.0 (meson build system), \
	GPL-2.0 with Linux-syscall-note or BSD-3-Clause (linux kernel headers), \
	GPL-2.0+ (utils), \
	LGPL-2.1+ (library), \
	MIT (qcam/assets/feathericons)
LIBCAMERA_RPI_LICENSE_FILES = \
	LICENSES/BSD-2-Clause.txt \
	LICENSES/BSD-3-Clause.txt \
	LICENSES/CC-BY-SA-4.0.txt \
	LICENSES/CC0-1.0.txt \
	LICENSES/GPL-2.0-only.txt \
	LICENSES/GPL-2.0-or-later.txt \
	LICENSES/LGPL-2.1-or-later.txt \
	LICENSES/Linux-syscall-note.txt \
	LICENSES/MIT.txt

LIBCAMERA_RPI_CXXFLAGS = $(TARGET_CXXFLAGS) -faligned-new

ifeq ($(BR2_PACKAGE_LIBCAMERA_RPI_PYTHON),y)
LIBCAMERA_RPI_DEPENDENCIES += python3 python-pybind
LIBCAMERA_RPI_CONF_OPTS += -Dpycamera=enabled
endif

# The cam test tool
ifeq ($(BR2_PACKAGE_LIBEVENT),y)
LIBCAMERA_RPI_CONF_OPTS += -Dcam=enabled
LIBCAMERA_RPI_DEPENDENCIES += libevent
endif

ifeq ($(BR2_PACKAGE_JPEG),y)
LIBCAMERA_RPI_DEPENDENCIES += jpeg
endif

ifeq ($(BR2_PACKAGE_LIBDRM),y)
LIBCAMERA_RPI_DEPENDENCIES += libdrm
endif

ifeq ($(BR2_PACKAGE_HAS_UDEV),y)
LIBCAMERA_RPI_CONF_OPTS += -Dudev=enabled
LIBCAMERA_RPI_DEPENDENCIES += udev
endif

# Open-Source IPA shlibs need to be signed in order to be runnable within the
# same process, otherwise they are deemed Closed-Source and run in another
# process and communicate over IPC.
# Buildroot may strip symbols, so they are stripped before meson install
# signs them; otherwise the signature won't match the shlib on the rootfs.
LIBCAMERA_RPI_STRIP_FIND_CMD = \
	find $(@D)/buildroot-build/src/ipa \
	$(if $(call qstrip,$(BR2_STRIP_EXCLUDE_FILES)), \
		-not \( $(call findfileclauses,$(call qstrip,$(BR2_STRIP_EXCLUDE_FILES))) \) ) \
	-type f -name 'ipa_*.so' -print0

define LIBCAMERA_RPI_BUILD_STRIP_IPA_SO
	$(LIBCAMERA_RPI_STRIP_FIND_CMD) | xargs --no-run-if-empty -0 $(STRIPCMD)
endef

LIBCAMERA_RPI_POST_BUILD_HOOKS += LIBCAMERA_RPI_BUILD_STRIP_IPA_SO

$(eval $(meson-package))
