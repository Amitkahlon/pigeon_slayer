#include <linux/ioctl.h>

struct pigeon_pos {
    int pan_deci;    /* pan angle in tenths of a degree: 952 = 95.2° */
    int tilt_deci;
};

#define PIGEON_IOC_MAGIC    'p'
#define PIGEON_IOC_SET_POS  _IOW(PIGEON_IOC_MAGIC, 1, struct pigeon_pos)
#define PIGEON_IOC_GET_POS  _IOR(PIGEON_IOC_MAGIC, 2, struct pigeon_pos)