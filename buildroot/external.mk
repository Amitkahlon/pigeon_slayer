# Make every package in package/ known to Buildroot
include $(sort $(wildcard $(BR2_EXTERNAL_PIGEON_SLAYER_PATH)/package/*/*.mk))
