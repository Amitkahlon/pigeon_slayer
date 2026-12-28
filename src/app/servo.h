/* Pan-tilt servos, through the kernel's PCA9685 PWM driver (/sys/class/pwm). */
#ifndef SERVO_H
#define SERVO_H

struct servo {
    const char *name;
    int channel;            /* output on the PCA9685 chip */
    double min, max;        /* safe angles, in degrees */
    char dir[128];          /* its sysfs folder, filled in by servo_init() */
};

extern struct servo pan, tilt;

/* All return 0 when OK, -1 on error (a message is printed). */
int servo_init(struct servo *s);
int servo_set_angle(struct servo *s, double angle);
int servo_off(struct servo *s);     /* stop the pulses: the servo goes limp */

#endif
