/* Turns the camera towards a point in the picture. */
#ifndef AIM_H
#define AIM_H

/* Prepares both servos and points the camera forward.
 * Returns 0 when OK, -1 on error. */
int aim_init(void);

/* Turns the camera a bit towards x, y (pixels in the picture). Call it again
 * with every new position. Returns 1 if it moved, 0 if it is already there. */
int aim(int x, int y);

#endif
