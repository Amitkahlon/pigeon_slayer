// SPDX-License-Identifier: GPL-2.0
/*
 * pigeon_ctrl: Pigeon Slayer kernel module, hello world for now.
 *
 *   insmod pigeon_ctrl.ko     load it    -> "loaded" in dmesg
 *   rmmod pigeon_ctrl         unload it  -> "unloaded" in dmesg
 */
#include <linux/init.h>
#include <linux/module.h>

static int __init pigeon_ctrl_init(void)
{
	pr_info("pigeon_ctrl: hello, loaded\n");
	return 0;
}

static void __exit pigeon_ctrl_exit(void)
{
	pr_info("pigeon_ctrl: goodbye, unloaded\n");
}

module_init(pigeon_ctrl_init);
module_exit(pigeon_ctrl_exit);

MODULE_LICENSE("GPL");
MODULE_AUTHOR("Amit Kahlon");
MODULE_DESCRIPTION("Pigeon Slayer control driver");
