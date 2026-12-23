################################################################################
#
# libpisp
#
################################################################################

# Same version libcamera pins in subprojects/libpisp.wrap
LIBPISP_VERSION = 1.3.0
LIBPISP_SITE = $(call github,raspberrypi,libpisp,v$(LIBPISP_VERSION))
LIBPISP_LICENSE = BSD-2-Clause
LIBPISP_LICENSE_FILES = LICENSES/BSD-2-Clause.txt
LIBPISP_INSTALL_STAGING = YES
LIBPISP_DEPENDENCIES = host-pkgconf json-for-modern-cpp
LIBPISP_CONF_OPTS = \
	-Dlogging=disabled \
	-Dexamples=false \
	-Dwerror=false

$(eval $(meson-package))
