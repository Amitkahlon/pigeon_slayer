#include "servo.h"

#include <stdio.h>
#include <unistd.h>

/* The PCA9685 servo chip. It is the only PWM chip on the Pi now; if another
 * one is ever enabled, this number may change. */
#define CHIP "/sys/class/pwm/pwmchip0"

#define PERIOD_NS    20000000L      /* 20 ms: one pulse, 50 times a second */
#define PULSE_MIN_NS 500000L        /* 0.5 ms = 0 degrees */
#define PULSE_MAX_NS 2500000L       /* 2.5 ms = 180 degrees */

/* Safe angles measured on the real HAT (poc branch, pantilt_config.json) */
struct servo pan  = { .name = "pan",  .channel = 1, .min = 19.0, .max = 169.0 }; 
struct servo tilt = { .name = "tilt", .channel = 0, .min = 63.8, .max = 123.8 };

/* Same as: echo value > dir/file */
static int write_number(const char *dir, const char *file, long value)
{
    char path[192];
    snprintf(path, sizeof(path), "%s/%s", dir, file);

    FILE *f = fopen(path, "w");
    if (!f) {
        perror(path);
        return -1;
    }
    fprintf(f, "%ld", value);
    if (fclose(f) != 0) {           /* the driver's answer arrives here */
        perror(path);
        return -1;
    }
    return 0;
}

/* How long the pulse must be, in nanoseconds, for this angle (0..180). */
static long angle_to_duty_ns(double angle)
{
    return PULSE_MIN_NS + (angle / 180) * (PULSE_MAX_NS - PULSE_MIN_NS);
}

int servo_init(struct servo *s)
{
    if (access(CHIP, F_OK) != 0) {
        fprintf(stderr, "PCA9685 not found: is its dtoverlay in config.txt?\n");
        return -1;
    }

    /* Ask for the channel's folder (pwm0, pwm1), unless it is already there */
    snprintf(s->dir, sizeof(s->dir), "%s/pwm%d", CHIP, s->channel);
    if (access(s->dir, F_OK) != 0 && write_number(CHIP, "export", s->channel) != 0)
        return -1;

    return write_number(s->dir, "period", PERIOD_NS);
}

int servo_set_angle(struct servo *s, double angle)
{
    if (!(angle >= s->min && angle <= s->max)) {
        fprintf(stderr, "%s: %.1f is outside %.1f..%.1f degrees\n",
                s->name, angle, s->min, s->max);
        return -1;
    }

    long duty = angle_to_duty_ns(angle);
    if (duty < PULSE_MIN_NS || duty > PULSE_MAX_NS) {
        fprintf(stderr, "%s: bad pulse of %ld ns, not sent\n", s->name, duty);
        return -1;
    }
    printf("%s: %.1f degrees = %ld ns\n", s->name, angle, duty);

    if (write_number(s->dir, "duty_cycle", duty) != 0)
        return -1;
    return write_number(s->dir, "enable", 1);
}

int servo_off(struct servo *s)
{
    return write_number(s->dir, "enable", 0);
}
