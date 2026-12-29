/* Pigeon Slayer control app. For now: move one servo by hand.
 *
 *   ./pigeon_app pan 90       turn the pan servo to 90 degrees
 *   ./pigeon_app tilt off     let the tilt servo go limp
 */
#include "../app/servo.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int main(int argc, char **argv)
{
    struct servo *s = NULL;

    if (argc == 3 && strcmp(argv[1], "pan") == 0)
        s = &pan;
    else if (argc == 3 && strcmp(argv[1], "tilt") == 0)
        s = &tilt;
    if (!s) {
        fprintf(stderr, "usage: %s pan|tilt ANGLE|off\n", argv[0]);
        return 1;
    }

    if (strcmp(argv[2], "off") == 0)
        return servo_init(s) == 0 && servo_off(s) == 0 ? 0 : 1;

    char *end;
    double angle = strtod(argv[2], &end);
    if (end == argv[2] || *end != '\0') {
        fprintf(stderr, "'%s' is not an angle\n", argv[2]);
        return 1;
    }
    return servo_init(s) == 0 && servo_set_angle(s, angle) == 0 ? 0 : 1;
}
