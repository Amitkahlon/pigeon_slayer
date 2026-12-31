/* Turns the camera towards a point in the picture. */
#ifndef AIM_H
#define AIM_H

/* Prepares both servos and points the camera forward.
 * Returns 0 when OK, -1 on error. */
int aim_init(void);

/* Turns the camera a bit towards x, y (pixels in the picture). Call it again
 * with every new position. Returns 1 if it moved, 0 if it is already there. */
int aim(int x, int y);


/* Turns pan by this many degrees, and remembers the new angle */
void aim_pan_step(double degrees);

/* Turns tilt back to 90 degrees, if it isn't there already */
void aim_tilt_middle(void);

/* The angles we last sent the servos to */
double aim_pan_angle();
double aim_tilt_angle();

#endif
