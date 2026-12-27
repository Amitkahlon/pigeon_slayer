// SPDX-License-Identifier: GPL-2.0
/*
 * pigeon_ctrl: Pigeon Slayer kernel module, hello world for now.
 *
 *   insmod pigeon_ctrl.ko     load it    -> "loaded" in dmesg
 *   rmmod pigeon_ctrl         unload it  -> "unloaded" in dmesg
 */
#include <linux/init.h>
#include <linux/module.h>
#include <linux/fs.h> 
#include <linux/i2c.h> 
#include <linux/miscdevice.h>  
#include "../inc/pigeon_ctrl.h"

#define MODULE_NAME "pigeon_ctrl"

static struct i2c_client *pca;   /* the PCA9685 chip */

/* Called when a program does open("/dev/pigeon_ctrl", ...) */
static int pigeon_open(struct inode *inode, struct file *file)
{
	pr_info(MODULE_NAME ": opened\n");
	return 0;		/* 0 = success: the program's open() works */
}

/* Called when the program does close(fd), or exits */
static int pigeon_release(struct inode *inode, struct file *file)
{
	pr_info(MODULE_NAME ": closed\n");
	return 0;
}

static long pigeon_ioctl(struct file *file, unsigned int cmd, unsigned long arg) {
	
	
	switch(cmd) {
		case PIGEON_IOC_SET_POS:
		
		break;

		case PIGEON_IOC_GET_POS:

		break;
	}


	return 0;
}

/*
 * The table of "when a program does X on /dev/pigeon_ctrl, call this".
 * Anything left out (read, write, ...) fails for the program with an error.
 * Later: .unlocked_ioctl = pigeon_ioctl for the ioctl commands.
 */
static const struct file_operations pigeon_fops = {
	.owner   = THIS_MODULE,	/* module cannot be unloaded while open */
	.open    = pigeon_open,
	.release = pigeon_release,
	.unlocked_ioctl = pigeon_ioctl
};
 
static int init_motors() {
	i2c_smbus_write_byte_data(pca, 0x00, 0x10);   /* MODE1: sleep (to set the rate) */
  i2c_smbus_write_byte_data(pca, 0xFE, 121);    /* PRESCALE: 50 Hz servo pulses */
  i2c_smbus_write_byte_data(pca, 0x00, 0x20);   /* wake up, auto-increment */
  usleep_range(5000, 6000);                     /* oscillator needs ~0.5 ms; wait 5 */
  i2c_smbus_write_byte_data(pca, 0x00, 0xA0);   /* restart outputs */
  i2c_smbus_write_byte_data(pca, 0x01, 0x04);   /* MODE2: normal outputs */

}

/*
 * The device itself. misc_register() makes it known to the kernel, which
 * then tells mdev, and mdev creates /dev/pigeon_ctrl. All misc devices share
 * the major number 10; the minor number is picked by the kernel.
 */
static struct miscdevice pigeon_miscdev = {
	.minor = MISC_DYNAMIC_MINOR,	/* let the kernel pick a free one */
	.name  = MODULE_NAME,		/* -> /dev/pigeon_ctrl */
	.fops  = &pigeon_fops,		/* what to call on open, close, ... */
};

static int __init pigeon_ctrl_init(void)
{
	int ret;

	struct i2c_adapter *bus = i2c_get_adapter(1);
	struct i2c_board_info info = { I2C_BOARD_INFO("pigeon_pca9675", 0x40)};


	if(!bus) {
		return -ENODEV;
	}

	pca = i2c_new_client_device(bus, &info);
	i2c_put_adapter(bus);

	if(IS_ERR(pca)) {
		return PTR_ERR(pca);
	}



	ret = misc_register(&pigeon_miscdev);
	if (ret) {
		/* e.g. the name is already used: insmod fails with this error */
		pr_err(MODULE_NAME ": misc_register failed: %d\n", ret);
		return ret;
	}
	pr_info(MODULE_NAME ": loaded, /dev/%s ready (minor %d)\n",
		pigeon_miscdev.name, pigeon_miscdev.minor);
	return 0;
}

static void __exit pigeon_ctrl_exit(void)
{
	misc_deregister(&pigeon_miscdev);	/* removes /dev/pigeon_ctrl */
	i2c_unregister_device(pca);
	pr_info(MODULE_NAME ": unloaded\n");
}

module_init(pigeon_ctrl_init);
module_exit(pigeon_ctrl_exit);

MODULE_LICENSE("GPL");
MODULE_AUTHOR("Amit Kahlon");
MODULE_DESCRIPTION("Pigeon Slayer control driver");
